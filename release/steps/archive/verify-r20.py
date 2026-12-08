"""Read back the flashable r20 FAT image; reject stale kernels and inert diagnostics."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tomllib

old, new = sys.argv[1:]
def read(image, name):
    return subprocess.check_output(['mtype', '-i', image, '::/EFI/UniXNU/' + name])
def digest(data):
    return hashlib.sha256(data).hexdigest()
def adt(data):
    result = {}
    def node(off, parent):
        np, nc = struct.unpack_from('<II', data, off); off += 8
        props = {}
        for _ in range(np):
            key = data[off:off+32].rstrip(b'\0').decode()
            size = struct.unpack_from('<I', data, off+32)[0] & 0x7fffffff; off += 36
            props[key] = data[off:off+size]; off += (size+3)&~3
        path = parent.rstrip('/') + '/' + props.get('name', b'').rstrip(b'\0').decode().strip('/')
        result.update({path+':'+k:v for k,v in props.items()})
        for _ in range(nc): off = node(off, path)
        return off
    assert node(0, '') == len(data)
    return result

a = tomllib.loads(read(old,'unixnu.toml').decode())
b = tomllib.loads(read(new,'unixnu.toml').decode())
oldargs, args = a['entry'][0]['args'].split(), b['entry'][0]['args'].split()
extra = ['sheng-build-tag=mrr-r20']
assert [x for x in args if x not in extra] == [x for x in oldargs if x != 'sheng-build-tag=mrr-r19']
assert all(args.count(x)==1 for x in extra + ['boot-progress=2','boot-diag-resume=15','offline-mobile-graphics-load=1','mrr-bl=1'])
assert len(' '.join(args).encode()) <= 1000
assert b['entry'][0]['title'] == 'mrr-w29 r20: backlight ownership and USB status'
normalized = dict(b['entry'][0]); normalized['args']=a['entry'][0]['args']; normalized['title']=a['entry'][0]['title']
assert normalized == a['entry'][0]
assert b['entry'][1:] == a['entry'][1:]
assert {k:v for k,v in b.items() if k!='entry'} == {k:v for k,v in a.items() if k!='entry'}
before, after = adt(read(old,'Payloads/kernel.macho.adt')), adt(read(new,'Payloads/kernel.macho.adt'))
changes = [k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)]
assert set(changes) == {'/device-tree/chosen:random-seed'}, changes
hashes = {}
for name in ['Payloads/kernel.macho','Payloads/kernel.macho.adt','Payloads/kernel.macho.trustcache',
             'Payloads/scratch-data.img','UNIXNU.EFI','DarwinBoot.efi']:
    current = read(new,name); previous=read(old,name)
    hashes[name]=digest(current)
    if name == 'Payloads/kernel.macho':
        assert current != previous
        kernel=current
    elif not name.endswith('.adt'): assert current==previous, name

# The static link must choose real code, not the weak no-op fallback definitions.
assert struct.unpack_from('<I',kernel)[0] == 0xfeedfacf
off=32; table=None
for _ in range(struct.unpack_from('<I',kernel,16)[0]):
    cmd,size=struct.unpack_from('<II',kernel,off)
    if cmd==2: table=struct.unpack_from('<4I',kernel,off+8)
    off+=size
assert table
symoff,count,stroff,strsize=table
strings=kernel[stroff:stroff+strsize]; symbols={}
for i in range(count):
    nameidx,kind,section,desc,address=struct.unpack_from('<IBBHQ',kernel,symoff+i*16)
    if not kind&0xe0 and kind&0x0e:
        name=strings[nameidx:strings.find(b'\0',nameidx)].decode()
        symbols[name]=(kind,desc,address)
required=['_boot_process_capture','_boot_process_snapshot','_boot_progress_init','_boot_progress_poll',
          '_boot_progress_prepare_scanout','_boot_progress_exit','_mrr_rt8555_backlight_start',
          '_native_backlight_stats','_native_backlight_request','_native_backlight_hw',
          '_qcom_usb_debug_get_status','_boot_progress_persist']
for name in required:
    assert name in symbols, name
    assert not symbols[name][1]&0x80, ('weak fallback',name,symbols[name])
assert b'BL stage=%d pair=%d' in kernel
assert b'boot_process_probe' in kernel
assert b'BLP E10=%x>%x/%x E154=%x>%x/%x' in kernel
assert b'USB phase=%u err=%u qcom=%u' in kernel
# EFI/Boot must not be populated.
listing=subprocess.run(['mdir','-i',new,'::/EFI/Boot'],capture_output=True)
assert listing.returncode != 0, listing.stdout.decode(errors='replace')
assert Path(new).stat().st_size == 208*1024*1024
report={'image':new,'sha256':digest(Path(new).read_bytes()),'bytes':Path(new).stat().st_size,
        'added_args':extra,'args_bytes':len(' '.join(args).encode()),'adt_changes':changes,
        'strong_symbols':required,'files':hashes,'hardware_execution':False}
print(json.dumps(report,indent=2))
Path(new+'.verified.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: r20 effective payload, real diagnostics, EFI paths and retained boot inputs')

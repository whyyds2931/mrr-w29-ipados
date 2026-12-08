"""Read back r29 FAT and prove the touch-only delta from the qualified r24."""
import hashlib,json,struct,subprocess,sys,tomllib
from pathlib import Path
old,new=sys.argv[1:]
def digest(b):return hashlib.sha256(b).hexdigest()
def read(image,name):return subprocess.check_output(['mtype','-i',image,'::/EFI/UniXNU/'+name])
def adt(data):
    result={}
    def node(off,parent):
        np,nc=struct.unpack_from('<II',data,off);off+=8;props={}
        for _ in range(np):
            key=data[off:off+32].rstrip(b'\0').decode();size=struct.unpack_from('<I',data,off+32)[0]&0x7fffffff;off+=36
            props[key]=data[off:off+size];off+=(size+3)&~3
        path=parent.rstrip('/')+'/'+props.get('name',b'').rstrip(b'\0').decode().strip('/')
        result.update({path+':'+k:v for k,v in props.items()})
        for _ in range(nc):off=node(off,path)
        return off
    assert node(0,'')==len(data)
    return result
assert digest(Path(old).read_bytes())=='d229e42e63245768f7125eea9116dcc5be4d00b6662d198e833bb28a8718bc7e'
a=tomllib.loads(read(old,'unixnu.toml').decode());b=tomllib.loads(read(new,'unixnu.toml').decode())
before=a['entry'][0]['args'].split();after=b['entry'][0]['args'].split()
assert [x for x in after if x not in ('sheng-build-tag=mrr-r29','mrr-touch=1')]==[x for x in before if x!='sheng-build-tag=mrr-r24']
for arg in ('sheng-build-tag=mrr-r29','mrr-touch=1','ram-data-volatile-mib=1024','qcom-usb-ctl=1','mrr-bl=1'):assert after.count(arg)==1
assert not any(x.startswith('sheng-data-persist=') for x in after)
assert len(b['entry'][0]['args'].encode())<1000
assert b['entry'][0]['title']=='mrr-w29 r29: GT7382 power and reset'
normalized=dict(b['entry'][0]);normalized['args']=a['entry'][0]['args'];normalized['title']=a['entry'][0]['title']
assert normalized==a['entry'][0]
assert b['entry'][1:]==a['entry'][1:]
assert {k:v for k,v in b.items() if k!='entry'}=={k:v for k,v in a.items() if k!='entry'}
aa=adt(read(old,'Payloads/kernel.macho.adt'));bb=adt(read(new,'Payloads/kernel.macho.adt'))
changes=[k for k in aa.keys()|bb.keys() if aa.get(k)!=bb.get(k)]
assert set(changes)=={'/device-tree/chosen:random-seed'},changes
files={}
for name in ('UNIXNU.EFI','DarwinBoot.efi','Payloads/kernel.macho.trustcache'):
    data=read(new,name);assert data==read(old,name),name;files[name]=digest(data)
seed=read(new,'Payloads/scratch-data.img')
assert digest(seed)=='16975fb5fc39b2d99922d0a426ca219708c2b8c4a709f5bd26eac6e30a0bf946'
assert seed[:8]==b'DBRDISK1' and struct.unpack_from('<Q',seed,16)[0]==8<<30
files['Payloads/scratch-data.img']=digest(seed)
kernel=read(new,'Payloads/kernel.macho');assert kernel!=read(old,'Payloads/kernel.macho')
files['Payloads/kernel.macho']=digest(kernel)
for text in (b'04E7E14D-FAA4-4C36-95CA-75390B9BC0FE',b'ram-data-volatile-mib',b'NativeRamBlock: volatile Data bytes=',b'MRR DATA bytes=',b'MRR FAULT pid=',b'MRR REASON pid=',b'MRR THREAD pass=',b'MRR TOUCH stage=',b'MRR TOUCH_SETUP if=',b'MRR TOUCH_CLOCK dfs=',b'MRR TOUCH_XFER phase=',b'MRR TOUCH_POWER step=',b'MRR TOUCH_PINS sda=',b'MRR TOUCH_DFS ',b'MRR POWERKEY stage=',b'MRR TOUCH PID 7382 verified',b'MRR-W29 Goodix GT7382'):
    assert text in kernel,text
assert b'7F00D031-C00B-4368-A3FF-D4788A1323D6' not in kernel
off=32;table=None
for _ in range(struct.unpack_from('<I',kernel,16)[0]):
    cmd,size=struct.unpack_from('<II',kernel,off)
    if cmd==2:table=struct.unpack_from('<4I',kernel,off+8)
    off+=size
assert table
no,nc,so,ss=table;syms={}
for i in range(nc):
    nameidx,kind,section,desc,value=struct.unpack_from('<IBBHQ',kernel,no+i*16)
    if kind&0xe and not kind&0xe0:
        start=so+nameidx;syms[kernel[start:kernel.find(b'\0',start)].decode()]=(desc,value)
for name in ('_qcom_usb_debug_init','_boot_diag_flush','_boot_progress_exit_description','_native_ram_block_bytes','_native_ram_block_resident_bytes','_mrr_rt8555_backlight_start','_native_hid_input_probe','_mrr_touch_allocate','_mrr_touch_stats','_mrr_touch_setup','_mrr_touch_clock','_mrr_touch_trace','_mrr_touch_power','_mrr_touch_pins','_mrr_powerkey_stats'):
    assert name in syms and not syms[name][0]&0x80,name
assert '_boot_progress_exit_reason' not in syms
assert subprocess.run(['mdir','-i',new,'::/EFI/Boot'],capture_output=True).returncode!=0
assert Path(new).stat().st_size==208*1024*1024
report=dict(image=new,sha256=digest(Path(new).read_bytes()),bytes=Path(new).stat().st_size,args_bytes=len(b['entry'][0]['args'].encode()),adt_changes=changes,files=files,hardware_execution=False)
Path(new+'.verified.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2));print('PASS: r29 strong GT7382/HID symbols + diagnostics, retained r24 Data/EFI/trust/USB/backlight')

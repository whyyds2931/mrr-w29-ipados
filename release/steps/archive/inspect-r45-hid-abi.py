from pathlib import Path
import sys,json,struct,hashlib
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
tree=root/'out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29/tree'
sys.path.insert(0,str(root/'kits/XnuPrelink'))
from native_prelink import macho,backed_offset,exports
p=tree/'build/xnu-prelink/native-owner-mobile-graphics-candidate.macho'
b=p.read_bytes();m=macho(b);plan=json.loads(p.with_suffix('.json').read_text())
assert hashlib.sha256(b).hexdigest()==plan['candidate_sha256']
names={n:a for a,ns in exports(b,m).items() for n in ns}
def read(a,n):
    at=backed_offset(m['segments'],a,n,len(b));return b[at:at+n]
print('HASHES',json.dumps({k:v for k,v in plan['original_executable_sha256'].items() if 'HID' in k}))
for k,v in names.items():
    if ('HIDEvent' in k and ('__ZTV' in k or any(n in k for n in ('dispatchEvent','getType','getIntegerValue','setIntegerValue','getFixedValue','appendChild','getChildren')))):
        print(k,hex(v),read(v,32).hex())
for key in ('__ZTV16IOHIDEventDriver','__ZTV10IOHIDEvent','__ZTV17IOHIDEventService'):
    if key not in names:continue
    addr=names[key]+16
    print('TABLE',key,hex(addr))
    table=struct.unpack('<280Q',read(addr,280*8))
    for i in (18,23,24,25,198,255,256,257,258,259):
        print(i,hex(table[i]),[n for n,a in names.items() if a==table[i]][:4])
    print('ZEROS',[i for i,a in enumerate(table) if not a][:20])
print('EXTENTS',[(e['module'],e['segment'],hex(e['va']),e['size']) for e in plan['extents'] if 'HID' in e['module']])

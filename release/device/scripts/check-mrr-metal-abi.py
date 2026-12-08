#!/usr/bin/env python3
"""Check the supplied 21H461 IOAcceleratorES binding against an actual prelink.

This is static evidence; the runtime must still check the original parent size.
"""
import argparse, hashlib, json, struct, sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--kernel',type=Path,required=True)
p.add_argument('--report',type=Path,required=True)
p.add_argument('--plan',type=Path,required=True)
p.add_argument('--prelink-kit',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
sys.path.insert(0,str(a.prelink_kit))
from native_prelink import macho,backed_offset,exports
raw=a.kernel.read_bytes();im=macho(raw)
plan=json.loads(a.plan.read_text());report=json.loads(a.report.read_text())
def sha(data): return hashlib.sha256(data).hexdigest()
def read(addr,size):
    at=backed_offset(im['segments'],addr,size,len(raw))
    return raw[at:at+size]
assert sha(raw)==report['candidate_sha256'], 'Kernel/report mismatch'
assert plan['instance_bytes']==136 and plan['virtual_entries']==168
assert plan['operational_overrides']==[] and plan['metadata_overrides']==[0,1,7]
extents=[e for e in report['extents'] if e['module']=='com.apple.iokit.IOGPUFamily']
text=next(e for e in extents if e['segment']=='__TEXT_EXEC')
assert sha(read(text['va'],text['size']))==plan['original_iogpu_text_sha256'], 'Original IOGPU code differs'
for address,expected in plan['original_entry_sha256'].items():
    assert sha(read(int(address,16),32))==expected, 'Original class entry differs: '+address
names={n:addr for addr,group in exports(raw,im).items() for n in group}
base=struct.unpack('<168Q',read(names['__ZTV9IOService']+16,168*8))
table=struct.unpack('<168Q',read(int(plan['vptr'],16),168*8))
assert [i for i,(x,y) in enumerate(zip(base,table)) if x!=y]==[0,1,7], 'Operational vtable mismatch'
assert table[0]==int(plan['nondeleting_destructor'],16)
assert table[7]==int(plan['get_meta_class'],16)
assert read(int(plan['vptr'],16)+168*8,24)==bytes(24)
# Resolve the getter's ADRP/ADD pair to its actual metaclass.
pc=int(plan['get_meta_class'],16)
w0,w1,w2=struct.unpack('<3I',read(pc,12))
assert w0&0x9f00001f==0x90000000 and w1&0xffc003ff==0x91000000 and w2==0xd65f03c0
imm=((w0>>5)&0x7ffff)*4+((w0>>29)&3)
if imm&(1<<20): imm-=1<<21
meta=(pc&~4095)+(imm<<12)+((w1>>10)&4095)
assert meta==int(plan['metaclass'],16)
result=dict(kernel_sha256=sha(raw),plan_sha256=sha(a.plan.read_bytes()),
            original_iogpu_text_sha256=plan['original_iogpu_text_sha256'],
            metaclass=hex(meta),entry_hashes_verified=True,vtable_entries=168,
            operational_overrides=[],runtime_parent_verified=False)
a.output.parent.mkdir(parents=True,exist_ok=True)
a.output.write_text(json.dumps(result,indent=2)+'\n')
print('PASS: exact IOGPU code, IOAcceleratorES entry hashes, metaclass and 168-entry IOService ABI')

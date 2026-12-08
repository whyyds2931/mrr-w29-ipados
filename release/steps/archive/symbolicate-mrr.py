"""Resolve r23 shared-cache PCs using the matching owner's IPSW symbols (read-only)."""
import argparse
import hashlib
import json
import mmap
from pathlib import Path
import re
import struct
import subprocess

p=argparse.ArgumentParser()
p.add_argument('--cache',type=Path,default=Path('/home/whyyds/ipados-research/.cache/mrr-symbols'))
p.add_argument('--log',type=Path)
p.add_argument('--pc',type=lambda x:int(x,16))
p.add_argument('--slide',type=lambda x:int(x,16),default=0)
a=p.parse_args()
ref=a.cache/'reference/dyld_cache_format.h'
header=ref.read_text()
names=['dyld_cache_header','dyld_cache_image_text_info','dyld_cache_local_symbols_info','dyld_cache_local_symbols_entry_64']
definitions=[]
for name in names:
    match=re.search(r'struct '+name+r'\s*\{.*?\n\};',header,re.S)
    if not match:raise ValueError('Missing Apple structure '+name)
    definitions.append(match.group())
cpp=a.cache/'reference/offsets.cpp'
cpp.write_text('#include <cstdint>\n#include <cstddef>\n#include <cstdio>\ntypedef unsigned char uuid_t[16];\n'+'\n'.join(definitions)+'''
int main(){printf("%zu %zu %zu %zu %zu %zu %zu\\n",
offsetof(dyld_cache_header,imagesTextOffset),offsetof(dyld_cache_header,localSymbolsOffset),
offsetof(dyld_cache_header,sharedRegionStart),offsetof(dyld_cache_header,symbolFileUUID),
sizeof(dyld_cache_image_text_info),sizeof(dyld_cache_local_symbols_info),sizeof(dyld_cache_local_symbols_entry_64));}
''')
binary=cpp.with_suffix('')
subprocess.run(['g++','-std=c++17',str(cpp),'-o',str(binary)],check=True)
textoff,localoff,regionoff,uuidfield,ts,ls,es=map(int,subprocess.check_output([str(binary)],text=True).split())
if (ts,ls,es)!=(32,24,16):raise ValueError('Unexpected Apple ABI')
b=(a.cache/'dyld_shared_cache_arm64').read_bytes()
if b[:16].rstrip(b'\0')!=b'dyld_v1   arm64':raise ValueError('Wrong architecture')
region,region_size,maxslide=struct.unpack_from('<3Q',b,regionoff)
off,count=struct.unpack_from('<2Q',b,textoff)
images=[]
for i in range(count):
    _,va,size,path=struct.unpack_from('<16sQ2I',b,off+i*ts)
    end=b.find(b'\0',path)
    if not 0<=path<end<len(b):raise ValueError('Invalid image path')
    images.append((va,size,b[path:end].decode()))
symbolpath=a.cache/'dyld_shared_cache_arm64.symbols.fast'
provenance=json.loads(symbolpath.with_name(symbolpath.name+'.source.json').read_text())
with symbolpath.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as s:
    if hashlib.sha256(s).hexdigest()!=provenance['sha256']:raise ValueError('Symbol checksum mismatch')
    if s[88:104]!=b[uuidfield:uuidfield+16]:raise ValueError('Symbol UUID mismatch')
    lo,length=struct.unpack_from('<2Q',s,localoff)
    if lo+length>len(s):raise ValueError('Truncated local symbols')
    no,nc,so,ss,eo,ec=struct.unpack_from('<6I',s,lo)
    if max(no+nc*16,so+ss,eo+ec*es)>length:raise ValueError('Invalid local symbol bounds')
    entries={}
    for i in range(ec):
        key,start,n=struct.unpack_from('<Q2I',s,lo+eo+i*es)
        if start+n>nc:raise ValueError('Invalid nlist range')
        entries[key]=(start,n)
    def resolve(pc,slide):
        row=dict(pc=hex(pc),slide=hex(slide))
        if slide<0 or slide>maxslide or slide%4096:
            return dict(row,error='invalid cache slide')
        va=pc-slide
        row['unslid']=hex(va)
        im=next((im for im in images if im[0]<=va<im[0]+im[1]),None)
        if im is None:return dict(row,note='outside shared-cache text; executable symbols required')
        row['image']=im[2]
        best=None
        start,n=entries.get(im[0]-region,(0,0))
        for i in range(start,start+n):
            string,kind,section,_,value=struct.unpack_from('<IBBHQ',s,lo+no+i*16)
            if not kind&0xe0 and kind&0xe==0xe and section and im[0]<=value<=va and (best is None or value>best[0]):best=(value,string)
        if best:
            value,string=best
            if string>=ss:raise ValueError('Invalid symbol string')
            pos=lo+so+string;end=s.find(b'\0',pos,lo+so+ss)
            if end<pos:raise ValueError('Unterminated symbol')
            row.update(nearest_symbol=s[pos:end].decode(errors='replace'),offset=hex(va-value))
        return row
    results=[]
    if a.pc is not None:results.append(resolve(a.pc,a.slide))
    if a.log:
        seen=set()
        for line in a.log.read_text(errors='replace').splitlines():
            bt=re.match(r'p(\d+) (\S+) sig\d+ PC([0-9a-f]+) LR([0-9a-f]+).* \+([0-9a-f]+) bt(.*)',line)
            if bt:
                pid,name,pc,lr,slide,frames=bt.groups()
                pcs=[pc,lr]+frames.split()
                identity=(name,tuple(pcs),slide)
                if identity not in seen:
                    seen.add(identity)
                    results.append(dict(pid=pid,name=name,backtrace=[resolve(int(pc,16),int(slide,16)) for pc in pcs if int(pc,16)]))
            if 'MRR FAULT ' not in line and 'MRR THREAD ' not in line:continue
            fields=dict(re.findall(r'(\w+)=([^\s]+)',line))
            if not all(k in fields for k in ('pc','slide')):continue
            for key in ('pc','lr'):
                if key not in fields:continue
                pc=int(fields[key],16);slide=int(fields['slide'],16)
                identity=(fields.get('pid'),key,pc,slide)
                if not pc or identity in seen:continue
                seen.add(identity)
                results.append(dict(resolve(pc,slide),pid=fields.get('pid'),name=fields.get('name'),register=key))
    print(json.dumps(dict(uuid_matches=True,images=len(images),symbols=nc,reference_sha256=hashlib.sha256(ref.read_bytes()).hexdigest(),results=results),indent=2))

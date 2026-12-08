"""Read-only access to local owned IPSW APFS images for offline symbolication."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,'/home/whyyds/ipados-research/.cache/apfs-reader')
from dissect.apfs import APFS
import ctypes
from dissect.apfs import stream

# Independent MIT/Corellium decoder; pinned source recorded in r23 notes.
decoder=ctypes.CDLL('/home/whyyds/ipados-research/.cache/libzbitmap/libzbitmap.so')
decoder.zbm_decompress.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
decoder.zbm_decompress.restype=ctypes.c_int
def decompress_bitmap(data):
    source=ctypes.create_string_buffer(data)
    size=ctypes.c_size_t()
    result=decoder.zbm_decompress(None,0,source,len(data),ctypes.byref(size))
    if result or size.value>65536:
        raise ValueError(f'Invalid LZBITMAP block: result={result}, size={size.value}')
    target=ctypes.create_string_buffer(size.value)
    actual=ctypes.c_size_t()
    result=decoder.zbm_decompress(target,size.value,source,len(data),ctypes.byref(actual))
    if result or actual.value!=size.value:
        raise ValueError(f'LZBITMAP decode failed: result={result}, size={actual.value}')
    return target.raw[:actual.value]
stream.lzbitmap.decompress=decompress_bitmap

# Upstream FileStream reads the entire extent for each tiny compressed block.
# This read-only adapter reads just the requested aligned range; encryption is
# deliberately left to upstream. No APFS metadata or source file is modified.
original_file_read=stream.FileStream._read
def read_extent_range(self,offset,length):
    if self.volume.is_encrypted:return original_file_read(self,offset,length)
    result=[]
    while length:
        logical,physical,extent_length,_=self._lookup(offset)
        within=offset-logical
        count=min(length,extent_length-within)
        if within<0 or count<=0:raise ValueError('Invalid APFS extent bounds')
        block_skip,skip=divmod(within,self.align)
        blocks=(skip+count+self.align-1)//self.align
        data=self.volume.container._read_block(physical+block_skip,blocks)[skip:skip+count]
        if len(data)!=count:raise ValueError('Truncated APFS extent')
        result.append(data);offset+=count;length-=count
    return b''.join(result)
stream.FileStream._read=read_extent_range
p=argparse.ArgumentParser();p.add_argument('image',type=Path);p.add_argument('--path',default='/');p.add_argument('--extract',type=Path)
p.add_argument('--extract-dir',type=Path)
a=p.parse_args()
with a.image.open('rb') as image:
    apfs=APFS(image)
    for volume in apfs.volumes:
        print('VOLUME',volume.name,flush=True)
        try:node=volume.get(a.path)
        except Exception as exc:print(type(exc).__name__,str(exc));continue
        if a.extract_dir:
            a.extract_dir.mkdir(parents=True,exist_ok=True)
            for entry in node.iterdir():
                if not entry.name.startswith('dyld_shared_cache_arm64.') or entry.name.endswith('.symbols'):continue
                destination=a.extract_dir/entry.name
                digest=hashlib.sha256();size=0
                with volume.get(a.path+'/'+entry.name).open() as source,destination.open('xb') as target:
                    expected=source.size
                    while block:=source.read(1024*1024):
                        target.write(block);digest.update(block);size+=len(block)
                if size!=expected:raise ValueError('Incomplete APFS extraction')
                result=dict(source_image=str(a.image),path=a.path+'/'+entry.name,volume=volume.name,bytes=size,sha256=digest.hexdigest())
                destination.with_name(destination.name+'.source.json').write_text(json.dumps(result,indent=2)+'\n')
                print(json.dumps(result),flush=True)
            break
        elif a.extract:
            a.extract.parent.mkdir(parents=True,exist_ok=True)
            digest=hashlib.sha256();size=0
            with node.open() as source,a.extract.open('xb') as target:
                while block:=source.read(1024*1024):
                    target.write(block);digest.update(block);size+=len(block)
            result=dict(source_image=str(a.image),path=a.path,volume=volume.name,bytes=size,sha256=digest.hexdigest())
            a.extract.with_name(a.extract.name+'.source.json').write_text(json.dumps(result,indent=2)+'\n')
            print(json.dumps(result));break
        else:
            print([entry.name for entry in node.iterdir()])

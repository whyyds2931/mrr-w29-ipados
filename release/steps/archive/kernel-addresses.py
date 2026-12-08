"""Resolve kernel runtime addresses against this build's Mach-O symbols."""
import argparse,bisect,json,re,struct
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('kernel',type=Path);p.add_argument('log',type=Path);p.add_argument('--slide',type=lambda x:int(x,16),required=True);a=p.parse_args()
b=a.kernel.read_bytes()
if struct.unpack_from('<I',b)[0]!=0xfeedfacf:raise ValueError('Not Mach-O 64')
off=32;table=None;segments=[]
for _ in range(struct.unpack_from('<I',b,16)[0]):
    cmd,size=struct.unpack_from('<II',b,off)
    if cmd==2:table=struct.unpack_from('<4I',b,off+8)
    if cmd==0x19:
        va,vs=struct.unpack_from('<2Q',b,off+24);segments.append((va,va+vs))
    off+=size
if table is None:raise ValueError('No symbol table')
no,nc,so,ss=table;symbols=[]
for i in range(nc):
    string,kind,section,_,value=struct.unpack_from('<IBBHQ',b,no+i*16)
    if not kind&0xe0 and kind&0xe==0xe and section and string<ss:
        start=so+string;end=b.find(b'\0',start,so+ss)
        if end>=start:symbols.append((value,b[start:end].decode(errors='replace')))
symbols.sort();values=[v for v,_ in symbols]
addresses=sorted(set(int(x,16) for x in re.findall(r'(?:wait=|cont=|\bW|\bC)(f[0-9a-f]{15})',a.log.read_text(errors='replace'))))
out=[]
for addr in addresses:
    va=addr-a.slide;index=bisect.bisect_right(values,va)-1
    if not any(start<=va<end for start,end in segments):
        out.append(dict(address=hex(addr),note='outside static kernel segments; likely dynamic wait object'))
    elif index>=0:
        value,name=symbols[index];out.append(dict(address=hex(addr),symbol=name,offset=hex(va-value)))
print(json.dumps(out,indent=2))

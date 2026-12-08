from pathlib import Path
import re
import subprocess
import tempfile

root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
source=(dev/'drivers/Adreno650/NativeAdrenoPublish.cpp').read_text()
view=re.search(r'struct View \{[^}]+\};',source).group()
reuse=re.search(r'    if\(v && v->descriptor && v->token==type\) \{.*?\n    \}',source,re.S).group()
store=re.search(r'    if\(!status && v\)v->options=\*options;',source).group()
condition=re.search(r'if\((backing && backing->descriptor\(\).*?)\) \{',source,re.S).group(1)
assert len(condition)<300
unit='''#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
#include "NativeMetalFailure.h"
using IOOptionBits=unsigned;using uint32_t=unsigned;
struct IOMemoryDescriptor {unsigned refs=0;void retain(){++refs;}};
constexpr unsigned kIOMapAnywhere=1,kIOMapInhibitCache=2,kIOMapWriteCombineCache=4;
constexpr unsigned kIOReturnSuccess=0;
struct {int lock;} g;
unsigned native_adreno_view_diag[6];
void IOLockUnlock(int){}
'''+view+'''
unsigned cached(View *v,unsigned type,IOMemoryDescriptor **memory,unsigned *options) {
'''+reuse+'''
return 1;
}
void save(View *v,unsigned status,unsigned *options) {
'''+store+'''
}
struct Backing {bool sys,imp;IOMemoryDescriptor *desc;bool system(){return sys;}bool imported(){return imp;}IOMemoryDescriptor *descriptor(){return desc;}};
bool ownView(Backing *backing,View *v,unsigned native_adreno_owned_coherent,unsigned native_adreno_io_coherent) {
return '''+condition+''';
}
struct Gpu {std::string rows[64];unsigned row=0;void mark(unsigned value){if(value>=0xc000){row=value&63;rows[row].clear();}else{char a=(value>>7)&127,b=value&127;if(a)rows[row]+=a;if(b)rows[row]+=b;}}};
int main(){
 IOMemoryDescriptor desc;
 for(unsigned mode:{kIOMapAnywhere,kIOMapAnywhere|kIOMapInhibitCache,kIOMapAnywhere|kIOMapWriteCombineCache}){
  View v{7,&desc,0};save(&v,0,&mode);
  for(unsigned n=0;n<3;++n){unsigned options=0;IOMemoryDescriptor *out=nullptr;assert(cached(&v,7,&out,&options)==0);assert(out==&desc);assert(options==mode);}
 }
 View v{};Backing backing{false,false,&desc};
 assert(ownView(&backing,&v,1,1));assert(!ownView(&backing,&v,0,1));
 backing.imp=true;assert(!ownView(&backing,&v,1,1));
 backing.sys=true;assert(ownView(&backing,&v,0,0));
 Gpu gpu;std::string reason="runtime floor: Missing::MemoryType "+std::string(750,'x')+" exact failure suffix";
 nativeMetalFailure(gpu,"device",reason.c_str());std::string got;
 for(unsigned i=25;i<48;++i)if(!gpu.rows[i].empty())got+=gpu.rows[i].substr(3);
 assert(got==reason);assert(gpu.rows[24].find("truncated")==std::string::npos);
 nativeMetalFailure(gpu,"device",std::string(2000,'y').c_str());got.clear();
 for(unsigned i=25;i<48;++i)if(!gpu.rows[i].empty())got+=gpu.rows[i].substr(3);
 assert(got.size()==1760);assert(gpu.rows[24].find("truncated")!=std::string::npos);
 nativeMetalFailure(gpu,"device",nullptr);assert(gpu.rows[25]=="01 no error detail");assert(gpu.rows[26].empty());
}
'''
with tempfile.TemporaryDirectory() as temp:
    p=Path(temp);(p/'test.cpp').write_text(unit)
    subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-I',str(root/'drivers/AdrenoMetal'),str(p/'test.cpp'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
print('PASS: actual CPU view options/reuse, cached owned descriptor selection, long failure roundtrip and truncation',flush=True)

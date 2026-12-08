"""Execute the actual vector AIR body as native LLVM, including bounds/padding guards."""
from pathlib import Path
import re, subprocess
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
out=root/'build/r44-scanout-test'
out.mkdir(exist_ok=True)
s=(root/'drivers/AdrenoMetal/shaders/scanout_opaque4.ll').read_text()
body=s[s.index('define void'):s.index('\nattributes #0')]
body=body.replace('addrspace(1)','').replace('addrspace(2)','').replace(' #0','')
body+='''
define void @invoke(ptr %src, ptr %dst, ptr %params, i32 %x, i32 %y) {
  %gx = insertelement <2 x i32> zeroinitializer, i32 %x, i32 0
  %gid = insertelement <2 x i32> %gx, i32 %y, i32 1
  call void @scanout_opaque4(ptr %src, ptr %dst, ptr %params, <2 x i32> %gid)
  ret void
}
'''
(out/'shader.ll').write_text(body)
(out/'test.cpp').write_text(r'''
#include <cstdint>
#include <cstdio>
#include <vector>
#include <cassert>
extern "C" void invoke(const uint32_t*,uint32_t*,const uint32_t*,uint32_t,uint32_t);
int main() {
  const unsigned shapes[][4]={{4,1,8,12},{68,9,80,84},{1600,2560,1600,1600},{1604,17,1620,1632}};
  for(const auto &s:shapes) {
    const unsigned w=s[0],h=s[1],ss=s[2],ds=s[3];
    std::vector<uint32_t> a(ss*h+32),b(ds*h+32,0x5a5a5a5a);
    for(unsigned i=0;i<a.size();++i)a[i]=i*2654435761u;
    alignas(16) const uint32_t p[4]={w/4,h,ss,ds};
    for(unsigned y=0;y<(h+7)/8*8;++y)
      for(unsigned x=0;x<(w/4+15)/16*16;++x)invoke(a.data(),b.data(),p,x,y);
    for(unsigned i=0;i<b.size();++i) {
      const unsigned y=i/ds,x=i%ds;
      const auto want=y<h && x<w ? a[y*ss+x]|0xff000000u : 0x5a5a5a5a;
      if(b[i]!=want){printf("FAIL %ux%u at %u\n",w,h,i);return 1;}
    }
    printf("PASS actual LLVM %ux%u including alpha, padded pitches and dispatch/allocation guards\n",w,h);
  }
}
''')
clang='/usr/bin/clang'
subprocess.run([clang,'-mllvm','-opaque-pointers','-O2','-c',str(out/'shader.ll'),'-o',str(out/'shader.o')],check=True)
subprocess.run(['/usr/bin/g++','-std=c++17','-O2',str(out/'test.cpp'),str(out/'shader.o'),'-o',str(out/'test')],check=True)
subprocess.run([str(out/'test')],check=True)

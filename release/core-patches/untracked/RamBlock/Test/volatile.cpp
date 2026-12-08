// SPDX-License-Identifier: BSD-2-Clause-Patent
#include "../SparseDisk.h"
#include <cassert>
#include <cstdlib>
#include <cstdio>
#include <vector>
struct Ops {
 std::vector<uint8_t> buffer;
 uint8_t *allocate(){return static_cast<uint8_t *>(calloc(1,4096));}
 uint64_t read(uint64_t at,void *p,uint64_t n){memcpy(p,buffer.data()+at,n);return n;}
 uint64_t copy(uint64_t at,const void *p,uint64_t n){memcpy(buffer.data()+at,p,n);return n;}
};
int main(){
 uint64_t limit=0,size=8ULL<<30;
 assert(ramVolatileBudget(size,1024,6ULL<<30,&limit)&&limit==(1ULL<<30));
 assert(!ramVolatileBudget(size,0,6ULL<<30,&limit));
 assert(!ramVolatileBudget(size,2048,6ULL<<30,&limit));
 assert(!ramVolatileBudget((16ULL<<30)+4096,1024,6ULL<<30,&limit));
 assert(!ramVolatileBudget(size+1,1024,6ULL<<30,&limit));
 RamSparseDisk d={static_cast<uint8_t **>(calloc(size/4096,sizeof(uint8_t*))),size,0,8192};
 Ops ops;ops.buffer.assign(12288,0x37);bool oom=false;
 // Exercise the last pages of an actual 8-GiB address space, not a tiny proxy.
 uint64_t at=size-12288;
 assert(ramSparseIO(d,true,at,12288,ops,oom)==8192&&oom&&d.resident==8192);
 ops.buffer.assign(12288,0xff);
 assert(ramSparseIO(d,false,at,12288,ops,oom)==12288&&!oom);
 for(size_t i=0;i<12288;++i)assert(ops.buffer[i]==(i<8192?0x37:0));
 // Rewriting allocated pages still works after reaching the resident limit.
 ops.buffer.assign(4096,0x5a);
 assert(ramSparseIO(d,true,at,4096,ops,oom)==4096&&!oom&&d.resident==8192);
 assert(!ramSparseIO(d,true,size-4096,4096,ops,oom)&&oom);
 for(uint64_t i=0;i<size/4096;++i)free(d.pages[i]);free(d.pages);
 puts("PASS: 8-GiB volatile sparse high-offset I/O, budget rejection, truthful partial failure, existing-page overwrite");
}

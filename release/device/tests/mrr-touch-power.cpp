// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <map>
#include <vector>
#include <utility>
#include "../package/MrrTouchPower.h"
struct Model {
    std::map<unsigned,unsigned> regs;
    std::vector<std::pair<unsigned,unsigned>> votes,writes;
    bool complete=true,badCompletion=false,interrupts=true;
    static uint64_t time;
    static Model *current;
    static constexpr unsigned db=0x80860000,tcs=0x18220d00;
    Model(){
        current=this;time=0;regs[0xc3f000c]=db;regs[db]=1;regs[db+4]=0xc0330db;
        regs[db+8]=4;regs[db+12]=2<<16;
        entry(0,"ldoa13",0x40010);entry(1,"ldoc1",0x40120);
        regs[0x18220000]=0x20007;regs[0x1822000c]=(8<<12)|(16u<<27);
        regs[tcs+0x18]=regs[tcs+0x2a0+0x18]=1;regs[tcs]=0x80;
    }
    void entry(unsigned n,const char *name,unsigned address){
        unsigned at=db+144+n*24;
        for(unsigned i=0;name[i];++i)regs[at+(i&~3u)]|=unsigned(name[i])<<((i&3)*8);
        regs[at+16]=address;
    }
    static uint64_t now(){return time;}
    static void delay(unsigned us){time+=1000*us;}
    static bool mask(){bool old=current->interrupts;current->interrupts=false;return old;}
    static void restore(bool old){current->interrupts=old;}
    static unsigned read(void *p,unsigned a){time+=100;return static_cast<Model *>(p)->regs[a];}
    static void write(void *p,unsigned a,unsigned v){
        auto &h=*static_cast<Model *>(p);h.writes.push_back({a,v});
        assert(a>=tcs&&a<tcs+0x540); // never cmd-db, PMIC, sleep/wake TCS
        if(a==tcs+8){h.regs[tcs+4]&=~v;return;}
        h.regs[a]=v;
        if((a==tcs+0x14||a==tcs+0x2a0+0x14)&&(v&(1<<24))){
            unsigned base=a-0x14,slot=(base-tcs)/0x2a0;
            h.votes.push_back({h.regs[base+0x34],h.regs[base+0x38]});
            h.regs[base+0x18]=h.complete?1:0;
            h.regs[base+0x3c]=h.badCompletion?0x100:0x10100;
            if(h.complete)h.regs[tcs+4]|=1<<slot;
        }
    }
    MrrTouchPower::Ops ops(){return {{read,write,this},now,delay,mask,restore};}
};
uint64_t Model::time=0;Model *Model::current=nullptr;
static void resetTransport(){
    using namespace MrrTouchPower;
    mInCall=mSlotOwned=mInFlight=mInFlightEnable=mVoteOutstanding=false;mTcs=mAddress=0;
    failed=false;
}
int main(){
    using namespace MrrTouchPower;
    {Model h;assert(prepare(h.ops()));for(unsigned i=0;i<6;++i)assert(vote(i));assert(!vote(6));
     std::vector<std::pair<unsigned,unsigned>> expected={{0x40010,3008},{0x40018,7},{0x40014,1},{0x40120,1800},{0x40128,7},{0x40124,1}};
     assert(h.votes==expected&&h.interrupts);assert(h.regs[Model::tcs]==0x80&&h.regs[Model::tcs+4]==0);
     assert(h.regs[Model::tcs+0x14]==0&&h.regs[Model::tcs+0x1c]==0);}
    resetTransport();
    {Model h;h.regs[0xc3f000c]=0;assert(prepare(h.ops()));assert(!vote(0));assert(h.writes.empty()&&h.interrupts);}
    resetTransport();
    {Model h;h.regs[Model::db+144+16]=0x30010;assert(prepare(h.ops()));assert(!vote(0));assert(h.writes.empty());}
    resetTransport();
    {Model h;h.regs[Model::db+8]=0xffff0004;assert(prepare(h.ops()));assert(!vote(0));assert(h.writes.empty());}
    resetTransport();
    {Model h;h.regs[0x18220000]=0x30000;assert(!prepare(h.ops()));assert(h.writes.empty());}
    resetTransport();
    {Model h;h.regs[Model::tcs+0x2a0+0x18]=0;assert(prepare(h.ops()));assert(!vote(0));assert(h.writes.empty());}
    resetTransport();
    {Model h;h.complete=false;assert(prepare(h.ops()));assert(!vote(0));assert(h.interrupts&&mInFlight&&mSlotOwned);
     auto n=h.writes.size();assert(!vote(1));assert(h.writes.size()==n&&h.votes.size()==1);assert(!(h.regs[Model::tcs]&1));}
    resetTransport();
    {Model h;h.badCompletion=true;assert(prepare(h.ops()));assert(!vote(0));assert(h.interrupts&&failed);assert(!vote(1));assert(h.votes.size()==1);}
    puts("PASS: exact MRR rail votes; cmd-db corruption/type/bounds; RSC version/busy; completion/timeout quarantine; IRQ/slot preservation");
}

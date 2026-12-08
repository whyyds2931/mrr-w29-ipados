// SPDX-License-Identifier: BSD-2-Clause-Patent
#include "../package/MrrTouchI2c.h"
#include "../package/MrrTouchFrame.h"
#include "../package/MrrPowerKey.h"
#include <cassert>
#include <cstdio>
#include <deque>
#include <map>
#include <vector>
#include <random>
// Independent, actually used Linux decoder for differential validation.
#include "/mnt/h/matepad-linux/.scratch/touch-rate/driver/gt7382-frame.h"
struct HW {
    std::map<unsigned,unsigned> regs;
    std::deque<unsigned> fifo;
    std::vector<std::pair<unsigned,unsigned>> writes;
    bool acceptUpdate=true;
    unsigned dropWrite=~0u;
    static unsigned read(void *p,unsigned r){auto &h=*static_cast<HW *>(p);if(r==GENI_RX_FIFO_STATUS)return h.fifo.size();if(r==GENI_RX_FIFO){assert(!h.fifo.empty());unsigned x=h.fifo.front();h.fifo.pop_front();return x;}return h.regs[r];}
    static void write(void *p,unsigned r,unsigned v){auto &h=*static_cast<HW *>(p);h.writes.push_back({r,v});if(r==h.dropWrite)return;if(r==GENI_M_IRQ_CLEAR)h.regs[GENI_M_IRQ_STATUS]&=~v;else h.regs[r]=v;if(r==0x2008)h.regs[GENI_IF_DISABLE]=v&1;if(r==MrrTouchClock::root&&h.acceptUpdate)h.regs[r]&=~1u;}
    GeniIo io(){return {read,write,this};}
    HW(){regs[GENI_FW_REVISION]=3<<8;regs[GENI_CLK_CFG]=1;regs[GENI_SCL_COUNTERS]=1;regs[0xe24]=16<<16;}
    int step(MrrTouchI2c &b,unsigned irq){regs[GENI_M_IRQ_STATUS]=irq;return b.poll();}
};
static void frame(unsigned n,uint8_t *b,unsigned idbase=0){
    for(unsigned i=0;i<83;++i)b[i]=0;b[0]=0x80|n;
    for(unsigned i=0;i<n;++i){uint8_t *p=b+1+8*i;p[0]=idbase+i;p[1]=100+i;p[3]=200+i;p[5]=1;}
    unsigned sum=0;for(unsigned i=0;i<3+8*n-1;++i)sum+=b[i];b[3+8*n-1]=(uint8_t)-sum;
}
static void protocol(){
    std::mt19937 rng(7382);uint8_t b[83];
    for(unsigned k=0;k<20000;++k){
        frame(k%11,b,100);
        if(k%3)b[rng()%83]^=(uint8_t)rng();
        unsigned size=k%4?83:rng()%84,n=99,m=99;
        MrrTouch::Contact x[10];mrr_contact y[10];
        int a=MrrTouch::decode(b,size,x,n),c=mrr_decode(b,size,y,&m);
        assert(a==c && n==m);
        if(!a)for(unsigned i=0;i<n;++i)assert(x[i].id==y[i].id&&x[i].x==y[i].x&&x[i].y==y[i].y&&x[i].width==y[i].width);
    }
    MrrTouch::Slots s;MrrTouch::Contact c[10];unsigned n;uint8_t r[62];
    frame(10,b,100);assert(!MrrTouch::decode(b,83,c,n));
    assert(!s.releaseMissing(c,n,r));assert(s.update(c,n,r));assert(r[61]==10);
    for(unsigned i=0;i<10;++i)assert(r[1+6*i]==3 && r[2+6*i]<10);
    // Every hardware ID replaced: all ten old paths must lift before reuse.
    frame(10,b,30);assert(!MrrTouch::decode(b,83,c,n));assert(s.releaseMissing(c,n,r));
    for(unsigned i=0;i<10;++i)assert(r[1+6*i]==2);
    assert(s.update(c,n,r));assert(r[61]==10);
    unsigned kept=3;for(unsigned i=0;i<10;++i)if(c[i].id!=33)c[i].width=0;
    assert(s.releaseMissing(c,10,r));assert(s.update(c,10,r));assert(r[61]==1&&r[2]==kept);
    c[3].x=1599;c[3].y=2559;assert(s.update(c,10,r));assert(r[3]==255&&r[4]==127&&r[5]==255&&r[6]==127);
    assert(s.releaseMissing(nullptr,0,r));assert(r[1]==2&&r[2]==kept);
    assert(!s.update(nullptr,0,r));assert(!s.releaseMissing(nullptr,0,r));
}
static void busTests(){
    for(unsigned len: {1u,4u,17u,66u,83u}){
        HW h;MrrTouchI2c b;unsigned cfg=0;assert(b.prepare(h.io(),cfg));
        assert(!b.start(0x824e,84));assert(b.start(0x824e,len));assert(!b.start(0x824e,len));
        assert(h.step(b,GENI_M_TX_WATERMARK)==GeniPending);assert(h.regs[GENI_TX_FIFO]==0x4e82);
        assert(h.step(b,GENI_M_CMD_DONE)==GeniPending);assert(h.regs[GENI_RX_LEN]==len);
        unsigned at=0;
        while(at<len){unsigned chunk=0;while(at<len && chunk++<3){unsigned word=0;for(unsigned j=0;j<4&&at<len;++j,++at)word|=(at+1)<<(j*8);h.fifo.push_back(word);}
            int rc=h.step(b,1u<<26 | (at==len?GENI_M_CMD_DONE:0));assert(rc==(at==len?GeniDone:GeniPending));}
        for(unsigned i=0;i<len;++i)assert(b.data[i]==i+1);
        assert(!b.busy()&&!b.wedged);
        assert(b.start(0x824e,0,true));h.step(b,GENI_M_TX_WATERMARK);assert(h.regs[GENI_TX_LEN]==3&&h.regs[GENI_TX_FIFO]==0x4e82);
        assert(!(h.regs[GENI_M_CMD0]&GENI_STOP_STRETCH));assert(h.step(b,GENI_M_CMD_DONE)==GeniDone);
    }
    {HW h;MrrTouchI2c b;unsigned cfg;assert(b.prepare(h.io(),cfg));assert(b.start(0x8240,4));
     assert(b.timeout()==GeniPending);assert(b.timeout()==GeniPending);assert(b.timeout()==GeniFailed);
     assert(b.wedged&&!b.start(0x8240,4));}
    {HW h;MrrTouchI2c b;unsigned cfg;assert(b.prepare(h.io(),cfg));assert(b.start(0x8240,4));
     assert(h.step(b,GENI_M_CMD_FAILURE|GENI_M_CMD_DONE)==GeniPending);
     assert(h.step(b,GENI_M_CMD_CANCEL)==GeniFailed);assert(!b.wedged);assert(b.start(0x8240,4));}
    {HW h;MrrTouchI2c b;unsigned cfg;assert(b.prepare(h.io(),cfg));assert(b.start(0x824e,17));
     h.step(b,GENI_M_TX_WATERMARK|GENI_M_CMD_DONE);h.fifo.push_back(123);
     assert(h.step(b,GENI_M_CMD_DONE)==GeniPending);assert(b.error==GeniErrNoData);
     assert(h.step(b,GENI_M_CMD_CANCEL)==GeniFailed);}
    {HW h;MrrTouchI2c b;unsigned cfg;h.regs[GENI_FW_REVISION]=1<<8;assert(!b.prepare(h.io(),cfg));assert(h.writes.empty());}
    {HW h;MrrTouchI2c b;unsigned cfg;h.regs[0x40]=1;assert(!b.prepare(h.io(),cfg));assert(h.writes.empty());}
    {HW h;MrrTouchI2c b;unsigned cfg;h.regs[GENI_IF_DISABLE]=1;h.regs[0x2008]=5;h.regs[GENI_DMA_MODE]=1;h.regs[0xe18]=15;
     h.fifo.push_back(0xdeadbeef);assert(b.prepare(h.io(),cfg));assert(h.fifo.empty());
     assert(h.regs[0x2008]==4&&h.regs[GENI_DMA_MODE]==0&&h.regs[0xe18]==0);
     assert(b.setup[0]==1&&b.setup[3]==1&&b.setup[4]==1&&b.setup[5]==15&&b.setup[7]==0);}
    {HW h;MrrTouchI2c b;unsigned cfg;h.regs[0x40]=1;assert(!b.prepare(h.io(),cfg));assert(b.error==GeniErrBusy);
     b.recover();assert(h.step(b,GENI_M_CMD_CANCEL)==GeniFailed);h.regs[0x40]=0;assert(b.prepare(h.io(),cfg));}
    {HW h;MrrTouchI2c b;unsigned cfg;h.regs[GENI_SCL_COUNTERS]=0;assert(!b.prepare(h.io(),cfg));assert(b.setup[7]==0x102&&h.writes.empty());}
    {HW h;MrrTouchI2c b;unsigned cfg;h.regs[0xe24]=0;assert(!b.prepare(h.io(),cfg));assert(b.error==0x107);}
    {HW h;MrrTouchI2c b;unsigned cfg;h.dropWrite=0x814;assert(!b.prepare(h.io(),cfg));assert(b.error==0x108);}
    {HW h;MrrTouchI2c b;unsigned cfg;assert(b.prepare(h.io(),cfg));assert(h.regs[0x814]==16&&h.regs[0xe30]==15);
     assert(b.start(0x8240,4));h.step(b,GENI_M_TX_WATERMARK|GENI_M_CMD_DONE);
     h.regs[0x40]=1;h.regs[0x908]=3;h.regs[GENI_M_IRQ_STATUS]=0;b.timeout();
     assert(b.trace[0]==3&&b.trace[1]==(GENI_M_TX_WATERMARK|GENI_M_CMD_DONE)&&b.trace[4]==3&&b.trace[9]==16);}
    {HW h;MrrTouchI2c b;unsigned cfg;assert(b.prepare(h.io(),cfg));assert(b.start(0x8240,4));h.step(b,GENI_M_TX_WATERMARK|GENI_M_CMD_DONE);
     h.fifo.push_back(1);h.fifo.push_back(2);assert(h.step(b,GENI_M_CMD_DONE)==GeniPending);assert(b.error==GeniErrState);assert(h.step(b,GENI_M_CMD_CANCEL)==GeniFailed);}
}
static void powerTests(){
    HW core,owners,obs;core.regs[0]=0x50000000;core.regs[4]=512;core.regs[0x900+4*37]=8<<8;owners.regs[0x700+4*37]=0;
    MrrPowerKey p;unsigned version;int apid;assert(p.prepare(core.io(),owners.io(),obs.io(),version,apid));assert(apid==37);
    unsigned base=37*0x80;assert(!p.poll(0));assert(obs.writes.size()==1&&obs.writes[0].first==base&&obs.writes[0].second==0x8000100);
    auto sample=[&](unsigned now,unsigned raw){obs.regs[base+8]=1;obs.regs[base+0x18]=raw;return p.poll(now);};
    assert(!sample(1,1));assert(p.pressed==0);p.poll(21);assert(sample(22,1)&&p.pressed==1);
    p.poll(42);assert(!sample(43,0));p.poll(63);assert(!sample(64,1)); // bounce, stays pressed
    p.poll(84);assert(!sample(85,0));p.poll(105);assert(sample(106,0)&&p.pressed==0);
    // Failed reads cannot become physical key transitions; timeout never reuses observer.
    p.poll(126);obs.regs[base+8]=5;assert(!p.poll(127)&&p.errors==1&&p.pressed==0);
    p.poll(147);obs.regs[base+8]=0;assert(!p.poll(168)&&p.dead);auto writes=obs.writes.size();p.poll(200);assert(obs.writes.size()==writes);
    for(auto w:obs.writes)assert(w.first==base&&w.second==0x8000100); // ONLY PON read commands
    HW wrong;wrong.regs[0]=0x40000000;wrong.regs[4]=512;MrrPowerKey q;assert(!q.prepare(wrong.io(),owners.io(),obs.io(),version,apid));
}
static void clockTests(){
    using namespace MrrTouchClock;
    for(unsigned selected=0;selected<8;++selected){
        HW g,s;g.regs[root+0x14]=1;
        for(unsigned i=0;i<8;++i)g.regs[root+0x1c+4*i]=0x106;
        g.regs[root+0x1c+4*selected]=selected%2; // HID0 and HID1 both bypass
        s.regs[GENI_SCL_COUNTERS]=0;unsigned d[20];
        assert(!configure(g.io(),s.io(),nullptr,d));assert(d[5]==selected);
        assert(s.regs[MrrTouchClock::select]==selected&&s.regs[GENI_CLK_CFG]==0x21&&s.regs[GENI_SCL_COUNTERS]==0x502c16);
        assert(g.writes.empty()); // DFS table/shared clocks never rewritten
    }
    {HW g,s;g.regs[root+0x14]=1;for(unsigned i=0;i<8;++i)g.regs[root+0x1c+4*i]=i%2?0x2001:3;
     unsigned d[20];assert(configure(g.io(),s.io(),nullptr,d)==0x112);assert(g.writes.empty()&&s.writes.empty());}
    {HW g,s;g.regs[root+4]=0x100106;unsigned d[20];assert(!configure(g.io(),s.io(),nullptr,d));
     assert(g.regs[root+4]==1&&!(g.regs[root]&1));assert(g.writes.size()==2);}
    {HW g,s;g.regs[root+4]=0x106;g.acceptUpdate=false;unsigned d[20];
     assert(configure(g.io(),s.io(),nullptr,d)==0x113);assert(s.writes.empty());}
    {HW g,s;g.regs[root]=1;unsigned d[20];assert(configure(g.io(),s.io(),nullptr,d)==0x111);assert(g.writes.empty()&&s.writes.empty());}
    {HW g,s;s.regs[0x40]=1;unsigned d[20];assert(configure(g.io(),s.io(),nullptr,d)==GeniErrBusy);assert(g.writes.empty()&&s.writes.empty());}
    {HW g,s;s.regs[GENI_SCL_COUNTERS]=0;s.dropWrite=GENI_SCL_COUNTERS;unsigned d[20];assert(configure(g.io(),s.io(),nullptr,d)==0x115);}
    // Regression: the actual r26 boot state (I2C, M_CLK=11, SCL=0) now
    // reaches FIFO handoff, while a busy engine is recovered before any clocks.
    {HW g,s;MrrTouchI2c b;unsigned cfg;s.regs[GENI_CLK_CFG]=0x11;s.regs[GENI_SCL_COUNTERS]=0;GeniIo gi=g.io();
     s.regs[0x40]=1;assert(!b.prepare(s.io(),cfg,&gi));assert(b.error==GeniErrBusy&&s.writes.empty()&&g.writes.empty());
     b.recover();s.step(b,GENI_M_CMD_CANCEL);s.regs[0x40]=0;
     assert(b.prepare(s.io(),cfg,&gi));assert(cfg==0x03000021&&b.setup[1]==0&&b.clock[9]==0x502c16);}
}
int main(){protocol();busTests();powerTests();clockTests();puts("PASS: Linux decoder x20000; slots/releases; FIFO handoff/cancel/error/timeout; physical PON; DFS/source/SCL initialization and failures");}

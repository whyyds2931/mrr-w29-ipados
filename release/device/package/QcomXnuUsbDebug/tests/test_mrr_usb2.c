/* SPDX-License-Identifier: MIT */
#include "soc/MrrUsb2.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

struct reg { QUSB_U64 address; unsigned value; };
struct model {
    struct reg regs[80]; unsigned count, reads, writes, fail_read, fail_write;
    unsigned reset_seen, stale_dma, stuck_clock, stuck_update, delays;
};
static unsigned *reg(struct model *m,QUSB_U64 a)
{
    for(unsigned i=0;i<m->count;++i)if(m->regs[i].address==a)return &m->regs[i].value;
    assert(m->count<80);
    m->regs[m->count].address=a;
    return &m->regs[m->count++].value;
}
static int read_reg(void *cookie,QUSB_U64 a,QUSB_U32 *v)
{
    struct model *m=cookie;
    ++m->reads;
    if(m->reads==m->fail_read)return 0;
    /* No USB or PHY reads with a stopped bus; no SMMU/PMIC accesses at all. */
    if(a>=QUSB_DWC3_BASE&&a<QUSB_DWC3_BASE+QUD_DWC3_BYTES) {
        assert(m->reset_seen && !(*reg(m,QUSB_GCC_BASE+0xf000)&1));
        assert(!(*reg(m,QUSB_GCC_BASE+0xf010)&0x80000000u));
    } else assert((a>=QUSB_GCC_BASE&&a<QUSB_GCC_BASE+QUD_GCC_BYTES)||
                  (a>=MRR_USB_PHY_BASE&&a<MRR_USB_PHY_BASE+MRR_USB_PHY_BYTES));
    *v=*reg(m,a);
    if(m->stuck_clock&&a==QUSB_GCC_BASE+0xf018)*v|=0x80000000u;
    return 1;
}
static int write_reg(void *cookie,QUSB_U64 a,QUSB_U32 v)
{
    struct model *m=cookie;
    unsigned mask=mrr_usb_mask(a),*old=reg(m,a);
    assert(mask && !((v^*old)&~mask));
    if(!m->writes)assert(a==QUSB_GCC_BASE+0xf000 && (v&1));
    ++m->writes;
    if(m->writes==m->fail_write)return 0;
    if(a==QUSB_GCC_BASE+0xf000&&(v&1)) {
        m->reset_seen=1; m->stale_dma=0;
        *reg(m,QUSB_DWC3_BASE+0xc704)=0;
        *reg(m,QUSB_DWC3_BASE+0xc70c)=1u<<22;
    }
    assert(m->reset_seen && !m->stale_dma);
    if(a==QUSB_GCC_BASE+0xf020||a==QUSB_GCC_BASE+0xf038) {
        assert(*reg(m,QUSB_GCC_BASE+0xf000)&1);
        *old=m->stuck_update?v:v&~1u;
    } else if(mask==1 && a!=QUSB_GCC_BASE+0xf000 && a!=QUSB_GCC_BASE+0x12000)
        *old=v&~0x80000000u; /* branch starts */
    else *old=v;
    return 1;
}
static void delay(void *cookie,unsigned us) { struct model *m=cookie; assert(us<=1000);m->delays+=us; }
static void init(struct model *m)
{
    memset(m,0,sizeof(*m));m->stale_dma=1;
    *reg(m,QUSB_GCC_BASE+0xf004)=0x80000000;
    *reg(m,QUSB_GCC_BASE)=0x80000000;
    *reg(m,QUSB_GCC_BASE+4)=31;
    *reg(m,QUSB_GCC_BASE+0x40)=0x4000;
    *reg(m,QUSB_GCC_BASE+0xf024)=0x40000000;
    *reg(m,QUSB_GCC_BASE+0xf03c)=0x40000000;
    const unsigned cb[]={0xf07c,0xf010,0xf080,0xf018,0xf01c,0x8c010};
    for(unsigned i=0;i<6;++i)*reg(m,QUSB_GCC_BASE+cb[i])=0x80000000u;
    *reg(m,QUSB_DWC3_BASE+0xc120)=0x33313130;
    *reg(m,QUSB_DWC3_BASE+0xc704)=1u<<31;
    *reg(m,QUSB_DWC3_BASE+0xc110)=0x80003000;
    *reg(m,QUSB_DWC3_BASE+0xc200)=0x80000140;
    *reg(m,QUSB_DWC3_BASE+0xf8808)=0x80000000;
    const unsigned phy[]={0x94,0x50,0x54,0x58,0xa0,0x60,0x5c,0x64,0x3c,0x6c,0x70};
    for(unsigned i=0;i<11;++i)*reg(m,MRR_USB_PHY_BASE+phy[i])=0xa5000000;
}
static MRR_USB_IO io_for(struct model *m,struct qcom_usb_platform_status *s)
{
    memset(s,0,sizeof(*s));
    MRR_USB_IO io={read_reg,write_reg,delay,m,s};return io;
}
int main(void)
{
    struct model m; struct qcom_usb_platform_status s;
    init(&m);MRR_USB_IO io=io_for(&m,&s);
    assert(mrr_usb_restart(&io));assert(s.stage==12&&s.error==0);
    assert(*reg(&m,QUSB_DWC3_BASE+0xc704)==0); /* never RUN_STOP before domain */
    assert(*reg(&m,QUSB_DWC3_BASE+0xf8808)==0x80000009);
    assert(*reg(&m,QUSB_GCC_BASE+0xf024)==0x40000105);
    assert(*reg(&m,QUSB_GCC_BASE+0xf03c)==0x40000001);
    assert(*reg(&m,QUSB_DWC3_BASE+0xc110)==0x80002000);
    assert(*reg(&m,MRR_USB_PHY_BASE+0xa0)==0xa5000002);
    assert(*reg(&m,MRR_USB_PHY_BASE+0x64)==0xa5000004);
    assert(*reg(&m,MRR_USB_PHY_BASE+0x6c)==0xa5000000); /* trim untouched */
    unsigned reads=m.reads,writes=m.writes;
    for(unsigned i=0;i<6;++i)assert(s.before[i]==0x80000000&&s.after[i]==1);
    /* Every read/write failure must stop initialization; no stale-DMA start.
     * Once mutation was attempted, the caller can hold reset and retain state. */
    for(unsigned kind=0;kind<2;++kind)for(unsigned n=1;n<=(kind?writes:reads);++n) {
        init(&m);io=io_for(&m,&s);
        if(kind)m.fail_write=n;else m.fail_read=n;
        assert(!mrr_usb_restart(&io));assert(s.error!=0&&s.stage<12);
        if(s.flags&1) {
            unsigned stage=s.stage,err=s.error,a=s.reg;
            assert(mrr_usb_hold_reset(&io));assert(s.flags&2);
            assert(s.stage==stage&&s.error==err&&s.reg==a);
            assert(*reg(&m,QUSB_GCC_BASE+0xf000)&1);
        } else assert(m.writes==0);
    }
    for(unsigned fault=0;fault<5;++fault) {
        init(&m);io=io_for(&m,&s);
        if(fault==0)*reg(&m,QUSB_GCC_BASE+0xf004)=0;
        if(fault==1)*reg(&m,QUSB_GCC_BASE+4)=30;
        if(fault==2)*reg(&m,QUSB_GCC_BASE+0xf050)=1;
        if(fault==3)m.stuck_clock=1;
        if(fault==4)m.stuck_update=1;
        assert(!mrr_usb_restart(&io));assert(m.delays<3000);
        if(fault<3)assert(m.writes==0);
        else assert(s.error==MrrUsbTimeout&&mrr_usb_hold_reset(&io));
    }
    assert(!mrr_usb_mask(QUSB_SMMU_BASE));assert(!mrr_usb_mask(QUSB_GCC_BASE));
    assert(!mrr_usb_mask(QUSB_GCC_BASE+0x52018));
    printf("MRR USB2: success, ordering, %u read/%u write failures, timeouts, preserved fields passed\n",reads,writes);
}

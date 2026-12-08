/* SPDX-License-Identifier: MIT
 * MRR-W29 USB2 restart, derived from register facts and ordering in this
 * board's Linux gcc-sm8250.c, dwc3-qcom-legacy.c and SNPS femto-v2 PHY driver.
 * See docs/12-r21-mrr-linux-usb.md in the device repository for pinned inputs.
 * Requires exclusive ownership after ExitBootServices and inherited PHY rails.
 * No PMIC/charging/OTG source writes, global SMMU writes or identity DMA.
 */
#ifndef MRR_USB2_H
#define MRR_USB2_H
#include "QcomUsbQualify.h"
#include "../include/QcomXnuUsbDebug.h"

#define MRR_USB_PHY_BASE 0x088e3000ULL
#define MRR_USB_PHY_BYTES 0x400u
typedef struct {
    QUSB_READ32 read;
    QUSB_WRITE32 write;
    QUSB_DELAY_US delay;
    void *cookie;
    struct qcom_usb_platform_status *status;
} MRR_USB_IO;
enum { MrrUsbOkay, MrrUsbRead, MrrUsbWrite, MrrUsbReadback,
       MrrUsbPower, MrrUsbPll, MrrUsbDivider, MrrUsbTimeout, MrrUsbCore };

/* The native adapter supplies a separate masked writer for this finite set.
 * Unrelated GCC and PHY bits are never writable through that callback. */
static unsigned mrr_usb_mask(QUSB_U64 a)
{
    if (a >= QUSB_GCC_BASE && a < QUSB_GCC_BASE + QUD_GCC_BYTES) {
        switch ((unsigned)(a-QUSB_GCC_BASE)) {
        case 0xf000: case 0x12000: return 1; /* USB and HS PHY block resets */
        case 0xf07c: case 0xf010: case 0xf080: case 0xf018:
        case 0xf01c: case 0x8c010: return 1; /* final Linux DT's six branches */
        case 0xf024: case 0xf03c: return 0x10371f; /* SRC/DIV/MODE/HW_CLK_CTRL */
        case 0xf020: case 0xf038: return 1; /* RCG UPDATE, never PLL control */
        default: return 0;
        }
    }
    if (a == QUSB_DWC3_BASE + 0xf8808) return 0x109; /* UTMI select/status/disable */
    if (a == QUSB_DWC3_BASE + 0xc110) return 3u << 12; /* DEVICE role */
    if (a == QUSB_DWC3_BASE + 0xc200) return (1u<<6)|(1u<<8);
    if (a >= MRR_USB_PHY_BASE && a < MRR_USB_PHY_BASE + MRR_USB_PHY_BYTES) {
        switch ((unsigned)(a-MRR_USB_PHY_BASE)) {
        case 0x94: return 2;
        case 0x50: return 2;
        case 0x54: return 0x74;
        case 0x58: return 0x30;
        case 0xa0: return 3;
        case 0x60: case 0x5c: case 0x3c: return 1;
        case 0x64: return 0xc;
        default: return 0;
        }
    }
    return 0;
}
static int mrr_usb_read(MRR_USB_IO *io, QUSB_U64 a, QUSB_U32 *v)
{
    io->status->reg = (unsigned)a;
    if (!io->read(io->cookie,a,v)) { io->status->error=MrrUsbRead; return 0; }
    io->status->actual=*v;
    return 1;
}
static int mrr_usb_set(MRR_USB_IO *io, QUSB_U64 a, unsigned mask, unsigned v)
{
    QUSB_U32 old, check;
    if ((mask & mrr_usb_mask(a)) != mask || (v & ~mask)) {
        io->status->error=MrrUsbWrite; return 0;
    }
    if (!mrr_usb_read(io,a,&old)) return 0;
    io->status->wanted=(old&~mask)|v;
    if (!io->write(io->cookie,a,io->status->wanted)) { io->status->error=MrrUsbWrite; return 0; }
    if (!mrr_usb_read(io,a,&check)) return 0;
    if ((check&mask)!=v) { io->status->error=MrrUsbReadback; return 0; }
    return 1;
}
static int mrr_usb_wait(MRR_USB_IO *io, QUSB_U64 a, unsigned mask, unsigned v)
{
    QUSB_U32 check;
    io->status->wanted=v;
    for (unsigned i=0;i<1000;++i) {
        if (!mrr_usb_read(io,a,&check)) return 0;
        if ((check&mask)==v) return 1;
        io->delay(io->cookie,1);
    }
    io->status->error=MrrUsbTimeout; return 0;
}
static int mrr_usb_rcg(MRR_USB_IO *io, unsigned off, unsigned cfg)
{
    QUSB_U32 cmd;
    if (!mrr_usb_wait(io,QUSB_GCC_BASE+off,1,0) ||
        !mrr_usb_set(io,QUSB_GCC_BASE+off+4,0x10371f,cfg) ||
        !mrr_usb_read(io,QUSB_GCC_BASE+off,&cmd)) return 0;
    /* UPDATE self-clears, so no write-equality check on this command bit. */
    if (!io->write(io->cookie,QUSB_GCC_BASE+off,cmd|1)) {
        io->status->error=MrrUsbWrite; return 0;
    }
    return mrr_usb_wait(io,QUSB_GCC_BASE+off,1,0);
}
static int mrr_usb_restart(MRR_USB_IO *io)
{
    static const unsigned clocks[]={0xf07c,0xf010,0xf080,0xf018,0xf01c,0x8c010};
    struct qcom_usb_platform_status *s=io->status;
    QUSB_U32 v;
    s->stage=1;
    /* r20 passed this check. No shared power-domain or PLL reprogramming. */
    if (!mrr_usb_read(io,QUSB_GCC_BASE+0xf004,&v)) return 0;
    if (!(v&(1u<<31)) || (v&3)) { s->error=MrrUsbPower; return 0; }
    /* Fixed lucid GPLL0: 19.2 MHz * (31 + 0x4000/65536) = 600 MHz.
     * Linux clk-alpha-pll.c LUCID/TRION layout; never retune this shared PLL. */
    s->stage=2;
    if (!mrr_usb_read(io,QUSB_GCC_BASE,&v)) return 0;
    if (!(v&(1u<<31))) { s->error=MrrUsbPll; return 0; }
    if (!mrr_usb_read(io,QUSB_GCC_BASE+4,&v)) return 0;
    if ((v&0xffff)!=31) { s->error=MrrUsbPll; return 0; }
    if (!mrr_usb_read(io,QUSB_GCC_BASE+0x40,&v)) return 0;
    if ((v&0xffff)!=0x4000) { s->error=MrrUsbPll; return 0; }
    /* This postdivider is read-only in Linux. Do not override its straps. */
    if (!mrr_usb_read(io,QUSB_GCC_BASE+0xf050,&v)) return 0;
    if (v&3) { s->error=MrrUsbDivider; return 0; }
    for (unsigned i=0;i<6;++i) {
        if (!mrr_usb_read(io,QUSB_GCC_BASE+clocks[i],&v)) return 0;
        s->before[i]=v;
    }
    s->stage=3;
    /* Reset BEFORE enabling any branch: discard firmware event/DMA state.
     * Linux reset_controller's USB30_PRIM_BCR, not a whole-device reset. */
    s->flags|=1; /* reset write may take effect even if its callback fails */
    if (!mrr_usb_set(io,QUSB_GCC_BASE+0xf000,1,1)) return 0;
    io->delay(io->cookie,100);
    s->stage=4;
    if (!mrr_usb_rcg(io,0xf020,0x105) || /* GPLL0 / 3, HID=2*3-1 */
        !mrr_usb_rcg(io,0xf038,1)) return 0; /* XO / 1, HID=1 */
    s->stage=5;
    for (unsigned i=0;i<6;++i)
        if (!mrr_usb_set(io,QUSB_GCC_BASE+clocks[i],1,1)) return 0;
    /* Some CLK_OFF indications depend on block reset, so poll after release. */
    s->stage=6;
    if (!mrr_usb_set(io,QUSB_GCC_BASE+0xf000,1,0)) return 0;
    io->delay(io->cookie,100);
    for (unsigned i=0;i<6;++i) {
        if (!mrr_usb_wait(io,QUSB_GCC_BASE+clocks[i],1u<<31,0)) return 0;
        s->after[i]=s->actual;
    }
    s->stage=7;
    /* Linux dwc3_qcom_select_utmi_clk: disable, select+status, enable. */
    if (!mrr_usb_set(io,QUSB_DWC3_BASE+0xf8808,0x100,0x100)) return 0;
    io->delay(io->cookie,100);
    if (!mrr_usb_set(io,QUSB_DWC3_BASE+0xf8808,9,9)) return 0;
    io->delay(io->cookie,100);
    if (!mrr_usb_set(io,QUSB_DWC3_BASE+0xf8808,0x100,0)) return 0;
    s->stage=8;
    if (!mrr_usb_read(io,QUSB_DWC3_BASE+0xc120,&v)) return 0;
    if ((v>>16)!=0x3331 && (v>>16)!=0x5533) { s->error=MrrUsbCore; return 0; }
    if (!mrr_usb_read(io,QUSB_DWC3_BASE+0xc704,&v)) return 0;
    if (v&(1u<<31)) { s->error=MrrUsbCore; return 0; }
    if (!mrr_usb_set(io,QUSB_DWC3_BASE+0xc110,3u<<12,2u<<12) ||
        !mrr_usb_set(io,QUSB_DWC3_BASE+0xc200,0x140,0)) return 0;
    s->stage=9;
    /* SNPS 7nm HS PHY, Linux femto-v2 initialization. Analog supplies and
     * RPMh XO votes remain inherited; this is NOT a regulator cold start.
     * Final MRR DT has no override/tuning properties: preserve trim fields. */
    if (!mrr_usb_set(io,QUSB_GCC_BASE+0x12000,1,1)) return 0;
    io->delay(io->cookie,100);
    if (!mrr_usb_set(io,QUSB_GCC_BASE+0x12000,1,0)) return 0;
    s->stage=10;
    static const unsigned seq[][3]={
        {0x94,2,2},{0x50,2,2},{0x54,0x70,0},{0x58,0x20,0x20},
        {0xa0,3,2},{0x58,0x10,0x10},{0x60,1,1},{0x5c,1,1},
        {0x64,0xc,0xc},{0x3c,1,1},{0x54,4,0},{0x50,2,0},
        {0x64,8,0},{0x94,2,0}
    };
    for (unsigned i=0;i<sizeof(seq)/sizeof(seq[0]);++i)
        if (!mrr_usb_set(io,MRR_USB_PHY_BASE+seq[i][0],seq[i][1],seq[i][2])) return 0;
    s->stage=11;
    if (!mrr_usb_wait(io,QUSB_DWC3_BASE+0xc70c,1u<<22,1u<<22)) return 0;
    s->stage=12; s->error=MrrUsbOkay;
    return 1;
}
static int mrr_usb_hold_reset(MRR_USB_IO *io)
{
    /* Preserve the original failure, including address and readback. */
    struct qcom_usb_platform_status saved=*io->status;
    int okay=mrr_usb_set(io,QUSB_GCC_BASE+0xf000,1,1);
    *io->status=saved;
    io->status->flags|=okay?2u:4u;
    return okay;
}
#endif

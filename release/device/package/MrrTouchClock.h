// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include "GeniI2c.h"
// MRR Linux: sm8250.dtsi XO=38.4MHz -> clk-rpmh.c sm8250 CXO div2.
// gcc-sm8250.c wrapper1 S5 RCGR=18600, TCXO selector0, HID width5.
// clk-rcg2.c DFS table and calc_rate; spi-geni-qcom.c selects DFS via SE+7c.
// i2c-qcom-geni.c 19.2MHz/400kHz: div2, high5, low11, cycle22.
// Only this touch SE source is configured. No PLL or shared wrapper reset.
namespace MrrTouchClock {
constexpr unsigned root=0x18600, select=0x7c, fields=0x371f;
inline bool xo(unsigned cfg){return !(cfg&0x3700) && (cfg&31)<=1;}
inline unsigned configure(const GeniIo &g,const GeniIo &s,void (*delay)(unsigned),unsigned (&d)[20]) {
    auto gr=[&](unsigned r){return g.read(g.ctx,root+r);};
    auto gw=[&](unsigned r,unsigned v){g.write(g.ctx,root+r,v);};
    auto sr=[&](unsigned r){return s.read(s.ctx,r);};
    auto sw=[&](unsigned r,unsigned v){s.write(s.ctx,r,v);};
    for(unsigned &v:d)v=0;
    d[0]=gr(0x14);d[1]=gr(4);d[2]=sr(select);d[3]=sr(GENI_CLK_CFG);d[4]=sr(GENI_SCL_COUNTERS);
    d[5]=~0u;
    auto done=[&](unsigned error){d[6]=gr(4);d[7]=sr(select);d[8]=sr(GENI_CLK_CFG);d[9]=sr(GENI_SCL_COUNTERS);d[10]=error;d[11]=gr(0);return error;};
    if(((sr(GENI_FW_REVISION)>>8)&255)!=3)return done(0x110);
    if(sr(0x40)&1)return done(GeniErrBusy);
    if(gr(0)&1)return done(0x111); // another update has not acknowledged
    unsigned slot=0;
    if(d[0]&1) {
        // Keep firmware DFS enabled. Select an evidenced 19.2MHz slot;
        // reject PLL/MND entries rather than assuming their parent rate.
        slot=8;
        for(unsigned i=0;i<8;++i){d[12+i]=gr(0x1c+4*i);if(slot==8&&xo(d[12+i]))slot=i;}
        if(slot==8)return done(0x112);
    } else if(!xo(d[1])) {
        // Linux __clk_rcg2_configure: source0, divider1, MND bypass,
        // clear HW clock control, preserve unrelated fields, then UPDATE.
        gw(4,(d[1]&~(fields|(1u<<20)))|1);
        gw(0,gr(0)|1);
        unsigned us=0;
        while((gr(0)&1)&&us<500){if(delay)delay(1);++us;}
        if(gr(0)&1)return done(0x113);
        if(!xo(gr(4)))return done(0x114);
    }
    d[5]=slot;
    sw(select,slot);sw(GENI_CLK_CFG,0x21);sw(GENI_SCL_COUNTERS,0x502c16);
    if(delay)delay(10);
    if((sr(select)&7)!=slot || sr(GENI_CLK_CFG)!=0x21 || sr(GENI_SCL_COUNTERS)!=0x502c16)return done(0x115);
    return done(0);
}
} // namespace MrrTouchClock

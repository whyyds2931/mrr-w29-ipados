// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include <stdint.h>
// Protocol source: Huawei tpkit/3_0/panel/gt8x/gtx8.c, verified on MRR-W29
// by H:/matepad-linux/.scratch/touch-rate/driver/{mrr_gt7382.c,gt7382-frame.h}.
namespace MrrTouch {
struct Contact {unsigned id,x,y,width;};
enum {Max=10,Bytes=83,ReportBytes=62};
// 0 valid, 1 not ready, 2 pen (not supported), -1 corrupt/truncated.
inline int decode(const uint8_t *b,unsigned size,Contact *out,unsigned &count) {
    count=0;
    if(!size)return -1;
    if(!(b[0]&0x80))return 1;
    if(b[0]&0x20)return 2;
    unsigned n=b[0]&15;
    if(n>Max || size<3+8*(n?n:1))return -1;
    if(n) {unsigned sum=0;for(unsigned i=0;i<3+8*n;++i)sum+=b[i];if(sum&255)return -1;}
    for(unsigned i=0;i<n;++i) {
        const uint8_t *p=b+1+8*i;
        out[i]={p[0],unsigned(p[1]|p[2]<<8),unsigned(p[3]|p[4]<<8),unsigned(p[5]|p[6]<<8)};
        if(out[i].id>=128 || out[i].x>1599 || out[i].y>2559)return -1;
        for(unsigned j=0;j<i;++j)if(out[j].id==out[i].id)return -1;
    }
    count=n;return 0;
}
// Controller trace IDs are NOT Apple path indices (which must be <31).
// Stable slots 0..9; release disappeared contacts before reusing a full set.
struct Slots {
    int id[Max]; unsigned x[Max]={},y[Max]={};
    Slots(){for(unsigned i=0;i<Max;++i)id[i]=-1;}
    static void clear(uint8_t *r){for(unsigned i=0;i<ReportBytes;++i)r[i]=0;r[0]=3;}
    static void put(uint8_t *r,unsigned slot,bool down,unsigned px,unsigned py) {
        unsigned n=r[61]++;uint8_t *p=r+1+n*6;
        unsigned sx=px*32767/1599,sy=py*32767/2559;
        p[0]=down?3:2;p[1]=(uint8_t)slot;p[2]=(uint8_t)sx;p[3]=(uint8_t)(sx>>8);p[4]=(uint8_t)sy;p[5]=(uint8_t)(sy>>8);
    }
    bool releaseMissing(const Contact *c,unsigned n,uint8_t *r) {
        clear(r);bool missing[Max]={},any=false;
        for(unsigned s=0;s<Max;++s)if(id[s]>=0) {
            bool kept=false;for(unsigned j=0;j<n;++j)if(c[j].width && c[j].id==(unsigned)id[s])kept=true;
            missing[s]=!kept;any|=!kept;
        }
        if(!any)return false;
        // Keep surviving contacts present during the release-only transition.
        for(unsigned s=0;s<Max;++s)if(id[s]>=0){put(r,s,!missing[s],x[s],y[s]);if(missing[s])id[s]=-1;}
        return true;
    }
    bool update(const Contact *c,unsigned n,uint8_t *r) {
        clear(r);
        for(unsigned j=0;j<n;++j)if(c[j].width) {
            unsigned s=0;while(s<Max && id[s]!=(int)c[j].id)++s;
            if(s==Max){s=0;while(s<Max && id[s]>=0)++s;}
            if(s==Max)return false; // Caller must releaseMissing first.
            id[s]=(int)c[j].id;x[s]=c[j].x;y[s]=c[j].y;
        }
        for(unsigned s=0;s<Max;++s)if(id[s]>=0)put(r,s,true,x[s],y[s]);
        return r[61]!=0;
    }
};
}

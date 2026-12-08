// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include "GeniI2c.h"
// MRR sm8250.dtsi: SPMI v5, EE0. pm8150.dtsi + MRR common.dtsi:
// SID0/PON0800 enabled as power key. Linux pm8941-pwrkey.c reads0810 bit0.
// Only observer EXT_READL commands; no PMIC write, IRQ or power-policy change.
class MrrPowerKey {
    GeniIo obs={}; unsigned offset=0,candidate=0,samples=0;
    bool pending=false,usable=false;
    uint64_t deadline=0,next=0;
public:
    unsigned raw=0,status=0,reads=0,errors=0,pressed=0;
    bool dead=false;
    bool prepare(const GeniIo &core,const GeniIo &owner,const GeniIo &observer,unsigned &version,int &apid) {
        version=core.read(core.ctx,0);apid=-1;
        if(version<0x50000000u||version>=0x60000000u)return false;
        unsigned count=core.read(core.ctx,4)&0x7ff;
        if(!count||count>512)return false;
        for(unsigned i=0;i<count;++i){
            unsigned entry=core.read(core.ctx,0x900+4*i);
            if(((entry>>8)&0xfff)!=8)continue;
            if(apid<0)apid=(int)i;
            if((owner.read(owner.ctx,0x700+4*i)&7)==0){apid=(int)i;break;}
        }
        if(apid<0)return false;
        obs=observer;offset=0x80*(unsigned)apid;usable=true;return true;
    }
    // True only for a debounced physical transition. Failure never becomes a
    // synthetic press. A silent channel is never reused while still in flight.
    bool poll(uint64_t now) {
        if(!usable||dead)return false;
        if(pending){
            status=obs.read(obs.ctx,offset+8);
            if(!(status&1)){if(now>=deadline){dead=true;++errors;}return false;}
            pending=false;next=now+20;
            if(status&14){++errors;samples=0;return false;}
            ++reads;raw=obs.read(obs.ctx,offset+0x18)&255;
            unsigned value=raw&1;
            if(candidate!=value){candidate=value;samples=1;}
            else if(samples<2)++samples;
            if(samples==2&&pressed!=candidate){pressed=candidate;return true;}
        } else if(now>=next) {
            obs.write(obs.ctx,offset,(1u<<27)|(0x10u<<4));
            pending=true;deadline=now+20;
        }
        return false;
    }
};

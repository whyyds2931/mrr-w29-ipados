// SPDX-License-Identifier: BSD-2-Clause-Patent
// MRR-W29 GT7382 -> original 21H461 IOHIDDevice. No Novatek/SPI component.
#include "OriginalHidDeviceABI.h"
#include "MrrTouchI2c.h"
#include "MrrTouchFrame.h"
#include "MrrPowerKey.h"
#include "MrrTouchPower.h"
#include "TouchBoard.h"
#include "MrrRt8555Pins.h"
#include <IOKit/IODeviceMemory.h>
#include <IOKit/IOBufferMemoryDescriptor.h>
#include <IOKit/IOWorkLoop.h>
#include <IOKit/IOTimerEventSource.h>
#include <libkern/c++/OSString.h>
#include <libkern/c++/OSIterator.h>
#include <libkern/c++/OSNumber.h>
#include <machine/machine_routines.h>
// stage, PID, frames, reports accepted, errors, last bus status, HID result,
// event service present, active fingers, PID attempts, bus config, timeouts,
// bad frames, pen frames, report attempts, stopped.
extern "C" {volatile uint32_t mrr_touch_stats[16];}
extern "C" {volatile uint32_t mrr_touch_setup[8],mrr_powerkey_stats[10];}
extern "C" {volatile uint32_t mrr_touch_clock[20];}
extern "C" {volatile uint32_t mrr_touch_trace[12],mrr_touch_pins[8];}
extern "C" {volatile uint32_t mrr_touch_power[12];}

// The original generic keyboard personality matches this first collection.
// It is never sent. Reference: qualified 21H461 HID path in dby/gts7xlwifi;
// the event service is explicitly identified as the integrated touch screen.
static const uint8_t descriptor[]={
    0x05,0x01,0x09,0x06,0xa1,0x01,0x85,0x01,
    0x05,0x07,0x19,0xe0,0x29,0xe7,0x15,0,0x25,1,0x75,1,0x95,8,0x81,2,
    0x75,8,0x95,1,0x81,3,0x19,0,0x29,0x65,0x15,0,0x25,0x65,0x75,8,0x95,6,0x81,0,
    // Consumer Power, report2 bit0, fed ONLY by the physical PON level.
    0x85,2,0x05,0x0c,0x09,0x30,0x15,0,0x25,1,0x75,1,0x95,1,0x81,2,
    0x75,7,0x95,1,0x81,3,0xc0,
    0x05,0x0d,0x09,4,0xa1,1,0x85,3,
#define FINGER_DESC \
    0x09,0x22,0xa1,2,0x09,0x42,0x15,0,0x25,1,0x75,1,0x95,1,0x81,2,0x09,0x47,0x81,2,0x75,6,0x95,1,0x81,3, \
    0x09,0x51,0x75,8,0x95,1,0x15,0,0x26,0xff,0,0x81,2, \
    0x05,1,0x09,0x30,0x15,0,0x26,0xff,0x7f,0x75,16,0x95,1,0x81,2,0x09,0x31,0x81,2,0x05,0x0d,0xc0,
    FINGER_DESC FINGER_DESC FINGER_DESC FINGER_DESC FINGER_DESC
    FINGER_DESC FINGER_DESC FINGER_DESC FINGER_DESC FINGER_DESC
#undef FINGER_DESC
    0x09,0x54,0x75,8,0x95,1,0x15,0,0x26,0xff,0,0x81,2,0xc0
};
class NativeHidInput : public IOHIDDevice {
    OSDeclareDefaultStructors(NativeHidInput)
    IOWorkLoop *loop=nullptr;
    IOTimerEventSource *timer=nullptr;
    IOMemoryMap *maps[9]={};
    volatile uint32_t *gcc=nullptr,*se=nullptr,*tlmm=nullptr;
    MrrTouchI2c bus;
    MrrPowerKey power;
    bool preparing=false,busMapped=false;
    unsigned sentPower=0;
    MrrTouch::Slots slots;
    uint8_t frame[MrrTouch::Bytes]={};
    unsigned operation=0,failures=0,attempts=0,frameBytes=0;
    enum {Pid=1,Head,Tail,Ack};
    uint64_t deadline=0,next=0,nextRegistry=0;
    bool stopped=false,baseStarted=false,added=false;
    static void bump(unsigned n){mrr_touch_stats[n]=mrr_touch_stats[n]+1;}
    static uint64_t nowMs(){uint64_t ns=0;absolutetime_to_nanoseconds(mach_absolute_time(),&ns);return ns/NSEC_PER_MSEC;}
    static unsigned read(void *ctx,unsigned r){return static_cast<volatile uint32_t *>(ctx)[r/4];}
    static void write(void *ctx,unsigned r,unsigned v){static_cast<volatile uint32_t *>(ctx)[r/4]=v;__asm__ volatile("dsb sy":::"memory");}
    static void delay(unsigned us){IODelay(us);}
    static uint64_t nowNs(){uint64_t ns=0;absolutetime_to_nanoseconds(mach_absolute_time(),&ns);return ns;}
    static bool maskInterrupts(){return ml_set_interrupts_enabled(false);}
    static void restoreInterrupts(bool state){ml_set_interrupts_enabled(state);}
    static unsigned powerRead(void *ctx,unsigned pa) {
        auto self=static_cast<NativeHidInput *>(ctx);
        const unsigned bases[]={0xc3f0000,0x80860000,0x18220000},sizes[]={0x1000,0x20000,0x4000};
        for(unsigned i=0;i<3;++i)if(pa>=bases[i]&&pa-bases[i]<=sizes[i]-4)
            return read((void *)self->maps[i+6]->getVirtualAddress(),pa-bases[i]);
        return ~0u;
    }
    static void powerWrite(void *ctx,unsigned pa,unsigned value) {
        auto self=static_cast<NativeHidInput *>(ctx);
        // Only APPS RSC DRV2 TCS block is writable; cmd-db/IMEM are read-only.
        if(pa>=0x18220d00&&pa<=0x18223ffc)write((void *)self->maps[8]->getVirtualAddress(),pa-0x18220000,value);
    }
    bool touchPower() {
        if((read((void *)se,0x40)&1)||((read((void *)se,GENI_FW_REVISION)>>8)&255)!=3) {
            mrr_touch_power[1]=0x204;return false;
        }
        volatile uint32_t *unused=nullptr;
        // sm8250.dtsi cmd-db/APPS RSC DRV2 and Qualcomm AOSS DB pointer.
        if(!map(6,0xc3f0000,0x1000,unused)||!map(7,0x80860000,0x20000,unused)||!map(8,0x18220000,0x4000,unused)) {
            mrr_touch_power[1]=0x201;return false;
        }
        MrrTouchPower::Ops ops={{powerRead,powerWrite,this},nowNs,delay,maskInterrupts,restoreInterrupts};
        bool ok=MrrTouchPower::prepare(ops);
        if(ok) {
            // Huawei gtx8_power_switch: hold reset low while enabling rails.
            void *t=(void *)tlmm;
            write(t,0x26004,read(t,0x26004)&~2u);
            unsigned cfg=MrrRt8555Pins::gpioOutput(read(t,0x26000));write(t,0x26000,cfg);
            if(read(t,0x26000)!=cfg){mrr_touch_power[1]=0x202;return false;}
            IODelay(100);
            for(unsigned i=0;i<6&&ok;++i){ok=MrrTouchPower::vote(i);if(i==2&&ok)IODelay(5);}
            if(ok) {
                IOSleep(15); // vendor IOVDD power-on delay
                unsigned irq=MrrRt8555Pins::claim(read(t,0x27000)&~(MrrRt8555Pins::mux|MrrRt8555Pins::pull|MrrRt8555Pins::oe));
                write(t,0x27000,irq);
                IOSleep(10); // GT7382 reset-low minimum
                write(t,0x26004,read(t,0x26004)|2u);
                IOSleep(440); // GT73X_QCOM_AFTER_RESET_DELAY from this board's vendor driver
                ok=(read(t,0x26004)&2)!=0;
                if(!ok)MrrTouchPower::trace[1]=0x203;
            }
        }
        for(unsigned i=0;i<12;++i)mrr_touch_power[i]=MrrTouchPower::trace[i];
        for(unsigned i=0;i<4;++i){mrr_touch_pins[2*i]=read((void *)tlmm,(36+i)*0x1000);mrr_touch_pins[2*i+1]=read((void *)tlmm,(36+i)*0x1000+4);}
        return ok;
    }
    bool prepareBus() {
        unsigned config=0;GeniIo io={read,write,(void *)se},g={read,write,(void *)gcc};busMapped=true;
        bool ok=bus.prepare(io,config,&g,delay);mrr_touch_stats[10]=config;
        for(unsigned i=0;i<20;++i)mrr_touch_clock[i]=bus.clock[i];
        return ok;
    }
    bool map(unsigned i,uint64_t pa,unsigned size,volatile uint32_t *&va) {
        IODeviceMemory *m=IODeviceMemory::withRange(pa,size);
        maps[i]=m?m->map(kIOMapAnywhere|kIOMapInhibitCache):nullptr;
        OSSafeReleaseNULL(m);
        va=maps[i]?reinterpret_cast<volatile uint32_t *>(maps[i]->getVirtualAddress()):nullptr;
        return va!=nullptr;
    }
    bool hardware() {
        // MRR Linux sm8250.dtsi: i2c13=a94000, QUP wrapper1 SE5.
        // gcc-sm8250.c: vote 52008 bits18..21 +27, S5 halt185fc.
        // pinctrl-sm8250.c: GPIO36/37/38/39 SOUTH; I2C mux slot1.
        using namespace MrrTouchBoard;
        if(!map(0,MrrTouchBoard::gcc,gccSize,gcc)||!map(1,MrrTouchBoard::se,seSize,se)||!map(2,tlmmSouth,tlmmSize,tlmm))return false;
        void *g=(void *)gcc,*t=(void *)tlmm;
        write(g,vote,read(g,vote)|voteBits);
        for(unsigned h:halts) {
            if(read(g,h)&2)continue; // hardware clock gating
            unsigned us=0;while((read(g,h)&(1u<<31)) && us<200){IODelay(1);++us;}
            if(us==200){IOLog("MRR TOUCH clock halt=%x\n",h);return false;}
        }
        for(unsigned pin=36;pin<=37;++pin) {
            unsigned before=read(t,pin*0x1000),want=MrrRt8555Pins::i2c(before);
            write(t,pin*0x1000,want);
            if(read(t,pin*0x1000)!=want)return false;
        }
        // r28 proved both bus lines and reset low; explicitly request the
        // documented MRR rails and release reset before any I2C command.
        if(!touchPower())return false;
        IOLog("MRR TOUCH pins36=%x 37=%x reset38=%x/%x irq39=%x/%x clk=%x scl=%x\n",
            read(t,0x24000),read(t,0x25000),read(t,0x26000),read(t,0x26004),
            read(t,0x27000),read(t,0x27004),read((void *)se,GENI_CLK_CFG),read((void *)se,GENI_SCL_COUNTERS));
        bool ok=prepareBus();
        for(unsigned i=0;i<8;++i)mrr_touch_setup[i]=bus.setup[i];
        if(!ok&&bus.error==GeniErrBusy){bus.recover();preparing=true;deadline=nowMs()+25;return true;}
        return ok;
    }
    void setupPowerKey() {
        // All windows/EE from MRR's sm8250.dtsi. Read-only observer path:
        // spmi-pmic-arb.c v5 apid map900, ownership700, obs stride80/EE0.
        volatile uint32_t *core=nullptr,*owners=nullptr,*observer=nullptr;
        if(!map(3,0xc440000,0x1100,core)||!map(4,0xc40a000,0x26000,owners)||!map(5,0xe600000,0x100000,observer)) {
            mrr_powerkey_stats[0]=(uint32_t)-1;return;
        }
        GeniIo a={read,write,(void *)core},b={read,write,(void *)owners},c={read,write,(void *)observer};
        unsigned version=0;int apid=-1;
        bool ok=power.prepare(a,b,c,version,apid);
        mrr_powerkey_stats[0]=ok?1:(uint32_t)-2;
        mrr_powerkey_stats[1]=version;mrr_powerkey_stats[2]=(uint32_t)apid;
    }
    void pollPower(uint64_t now) {
        power.poll(now);
        mrr_powerkey_stats[3]=power.reads;mrr_powerkey_stats[4]=power.errors;
        mrr_powerkey_stats[5]=power.raw;mrr_powerkey_stats[6]=power.pressed;
        mrr_powerkey_stats[8]=power.status;
        if(power.dead)mrr_powerkey_stats[0]=(uint32_t)-3;
        unsigned want=power.dead?0:power.pressed;
        if(want==sentPower||!mrr_touch_stats[7])return;
        uint8_t report[2]={2,(uint8_t)want};
        IOBufferMemoryDescriptor *b=IOBufferMemoryDescriptor::withBytes(report,sizeof report,kIODirectionNone);
        IOReturn rc=b?handleReport(b,0,0):kIOReturnNoMemory;OSSafeReleaseNULL(b);
        mrr_powerkey_stats[9]=(uint32_t)rc;
        if(rc==kIOReturnSuccess){sentPower=want;mrr_powerkey_stats[7]=mrr_powerkey_stats[7]+1;}
    }
    static IORegistryEntry *findDriver(IORegistryEntry *entry,unsigned depth) {
        if(!depth)return nullptr;
        OSIterator *it=entry->getChildIterator(gIOServicePlane);if(!it)return nullptr;
        IORegistryEntry *found=nullptr;
        while(OSObject *o=it->getNextObject()) {
            IORegistryEntry *e=OSDynamicCast(IORegistryEntry,o);if(!e)continue;
            if(e->metaCast("IOHIDEventDriver")){e->retain();found=e;break;}
            found=findDriver(e,depth-1);if(found)break;
        }
        it->release();return found;
    }
    void matchStatus() {
        IORegistryEntry *driver=findDriver(this,4);
        mrr_touch_stats[7]=driver!=nullptr;
        if(!driver)return;
        IORegistryEntry *interface=driver->getParentEntry(gIOServicePlane);
        IORegistryEntry *entries[]={driver,interface};
        for(IORegistryEntry *e:entries)if(e) {
            OSNumber *p=OSDynamicCast(OSNumber,e->getProperty("PrimaryUsagePage"));
            OSNumber *u=OSDynamicCast(OSNumber,e->getProperty("PrimaryUsage"));
            if(!p||!u||p->unsigned32BitValue()!=13||u->unsigned32BitValue()!=4) {
                e->setProperty("Built-In",kOSBooleanTrue);e->setProperty("DisplayIntegrated",kOSBooleanTrue);
                e->setProperty("PrimaryUsagePage",(unsigned long long)13,32);
                e->setProperty("PrimaryUsage",(unsigned long long)4,32);
            }
        }
        driver->release();
    }
    bool send(const uint8_t *report) {
        bump(14);
        IOBufferMemoryDescriptor *b=IOBufferMemoryDescriptor::withBytes(report,MrrTouch::ReportBytes,kIODirectionNone);
        IOReturn rc=b?handleReport(b,0,0):kIOReturnNoMemory;
        OSSafeReleaseNULL(b);mrr_touch_stats[6]=(uint32_t)rc;
        if(rc!=kIOReturnSuccess)return false;
        bump(3);return true;
    }
    void publish(const MrrTouch::Contact *c,unsigned n) {
        if(!mrr_touch_stats[7])return;
        uint8_t report[MrrTouch::ReportBytes];MrrTouch::Slots pending=slots;
        if(pending.releaseMissing(c,n,report)) {
            if(!send(report))return;
            slots=pending;
        }
        if(pending.update(c,n,report)) {
            if(!send(report))return;
            slots=pending;
        }
        unsigned active=0;for(unsigned s=0;s<MrrTouch::Max;++s)if(slots.id[s]>=0)++active;
        mrr_touch_stats[8]=active;
    }
    void fail(bool fatal=false) {
        bump(4);if(++failures>=3 || fatal)publish(nullptr,0);
        if(fatal || failures>=20){stopped=true;mrr_touch_stats[15]=1;mrr_touch_stats[0]=(uint32_t)-5;bus.disable();}
    }
    bool begin(unsigned op,uint64_t now) {
        operation=op;
        unsigned reg=op==Pid?0x8240:op==Tail?0x825f:0x824e;
        unsigned bytes=op==Pid?4:op==Head?17:op==Tail?frameBytes-17:0;
        if(!bus.start(reg,bytes,op==Ack)){fail(true);return false;}
        deadline=now+25;return true;
    }
    void completed(int result,uint64_t now) {
        if(result!=GeniDone) {
            for(unsigned i=0;i<12;++i)mrr_touch_trace[i]=bus.trace[i];
            for(unsigned i=0;i<4;++i){mrr_touch_pins[2*i]=read((void *)tlmm,(36+i)*0x1000);mrr_touch_pins[2*i+1]=read((void *)tlmm,(36+i)*0x1000+4);}
            mrr_touch_stats[5]=bus.errorStatus;
            if(bus.error==GeniErrTimeout)bump(11);
            // An unacknowledged cancel/abort never permits another command.
            fail(bus.wedged);next=now+100;
            if(operation==Pid){mrr_touch_stats[9]=++attempts;if(attempts>=20)fail(true);}
            operation=mrr_touch_stats[1]==0x32383337?Head:Pid;
            return;
        }
        if(operation==Pid) {
            ++attempts;mrr_touch_stats[9]=attempts;
            mrr_touch_stats[1]=bus.data[0]|bus.data[1]<<8|bus.data[2]<<16|uint32_t(bus.data[3])<<24;
            if(memcmp(bus.data,"7382",4)) {if(attempts>=20)fail(true);next=now+100;return;}
            failures=0;mrr_touch_stats[0]=4;operation=Head;next=now;
            IOLog("MRR TOUCH PID 7382 verified, integrated ten-finger input active\n");return;
        }
        if(operation==Head) {
            if(!(bus.data[0]&0x80)){next=now+4;return;}
            memset(frame,0,sizeof(frame));memcpy(frame,bus.data,17);frameBytes=17;
            unsigned n=frame[0]&15;
            if(!(frame[0]&0x20) && n>1 && n<=10) {frameBytes=3+8*n;begin(Tail,now);return;}
            begin(Ack,now);return;
        }
        if(operation==Tail){memcpy(frame+17,bus.data,frameBytes-17);begin(Ack,now);return;}
        // ACK completed before dispatch: never publish a packet twice.
        MrrTouch::Contact contacts[10];unsigned count=0;
        int rc=MrrTouch::decode(frame,frameBytes,contacts,count);
        if(rc==0){failures=0;bump(2);publish(contacts,count);}
        else if(rc==2){bump(13);publish(nullptr,0);}
        else {bump(12);fail();}
        operation=Head;next=now;
    }
    static void tick(OSObject *owner,IOTimerEventSource *sender) {
        NativeHidInput *self=static_cast<NativeHidInput *>(owner);uint64_t now=nowMs();
        if(now>=self->nextRegistry){self->matchStatus();self->nextRegistry=now+1000;}
        self->pollPower(now);
        if(!self->stopped) {
            if(self->bus.busy()) {
                int rc=self->bus.poll();
                if(rc==GeniPending && now>=self->deadline){rc=self->bus.timeout();self->deadline=now+25;}
                if(rc!=GeniPending) {
                    if(self->preparing) {
                        self->preparing=false;
                        if(self->bus.wedged||!self->prepareBus()){self->fail(true);}
                        else {mrr_touch_stats[0]=3;self->operation=Pid;self->next=now;}
                        // Keep the original pre-takeover register snapshot; only
                        // update result so a BUSY boot handoff stays observable.
                        mrr_touch_setup[7]=self->bus.wedged?0x106:self->bus.error;
                    } else self->completed(rc,now);
                }
            }
            if(!self->stopped && !self->bus.busy() && now>=self->next)self->begin(self->operation,now);
        } else if(mrr_touch_stats[8])self->publish(nullptr,0);
        if(self->bus.busy()&&!self->stopped)sender->setTimeoutUS(250);
        else sender->setTimeoutMS(4); // power-key input remains alive if touch stops
    }
public:
    IOWorkLoop *getWorkLoop() const override{return loop;}
    OSString *newTransportString() const override{return OSString::withCString("I2C");}
    OSString *newProductString() const override{return OSString::withCString("MRR-W29 Goodix GT7382");}
    IOReturn newReportDescriptor(IOMemoryDescriptor **out) const override {
        if(!out)return kIOReturnBadArgument;
        *out=IOBufferMemoryDescriptor::withBytes(descriptor,sizeof descriptor,kIODirectionNone);
        return *out?kIOReturnSuccess:kIOReturnNoMemory;
    }
    bool start(IOService *provider) override {
        loop=IOWorkLoop::workLoop();if(!loop)return false;
        if(!hardware()){mrr_touch_stats[0]=(uint32_t)-3;mrr_touch_stats[15]=1;stopped=true;}
        setupPowerKey();
        setProperty("HIDDefaultBehavior",true);setProperty("Built-In",true);
        setProperty("DisplayIntegrated",true);setProperty("DigitizerCollectionDispatch",true);
        if(!IOHIDDevice::start(provider))return false;
        baseStarted=true;
        timer=IOTimerEventSource::timerEventSource(this,tick);
        if(!timer||loop->addEventSource(timer)!=kIOReturnSuccess){IOHIDDevice::stop(provider);baseStarted=false;return false;}
        added=true;operation=Pid;if(!stopped)mrr_touch_stats[0]=preparing?2:3;
        timer->setTimeoutMS(1);return true;
    }
    void stop(IOService *provider) override {
        if(timer)timer->cancelTimeout();
        if(timer&&added){loop->removeEventSource(timer);added=false;}
        // Keep the MMIO mappings valid until the work loop has stopped.
        if(busMapped)bus.disable();
        if(baseStarted){IOHIDDevice::stop(provider);baseStarted=false;}
    }
    void free() override {
        OSSafeReleaseNULL(timer);OSSafeReleaseNULL(loop);
        for(unsigned i=0;i<9;++i)OSSafeReleaseNULL(maps[i]);
        IOHIDDevice::free();
    }
};
OSDefineMetaClassAndStructors(NativeHidInput,IOHIDDevice)
extern "C" IOService *mrr_touch_allocate(){return new NativeHidInput;}

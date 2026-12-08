// SPDX-License-Identifier: BSD-2-Clause-Patent
#include <IOKit/IOService.h>
#include <libkern/c++/OSKext.h>
#include <mach/kmod.h>
#include <pexpert/pexpert.h>
extern kmod_info_t g_kernel_kmod_info;
extern "C" kern_return_t OSKextLoadKextWithIdentifier(const char *);
extern "C" void mrr_touch_static_init() __asm__("__GLOBAL__sub_I_NativeHidInput.cpp");
extern "C" IOService *mrr_touch_allocate();
extern "C" volatile uint32_t mrr_touch_stats[16];
extern "C" void native_hid_input_probe() {
    unsigned enabled=0;
    if(!PE_parse_boot_argn("mrr-touch",&enabled,sizeof enabled)||enabled!=1||mrr_touch_stats[0])return;
    mrr_touch_stats[0]=1;
    int family=OSKextLoadKextWithIdentifier("com.apple.iokit.IOHIDFamily");
    int match=family?family:OSKext::loadKextWithIdentifier("com.apple.iokit.IOHIDEventDriver",true,false,kOSKextExcludeNone,kOSKextExcludeNone,nullptr);
    if(family||match){mrr_touch_stats[0]=(uint32_t)-1;IOLog("MRR TOUCH HID load family=%x event=%x\n",family,match);return;}
    const OSSymbol *name=OSSymbol::withCString("IOHIDDevice");
    const OSMetaClass *meta=name?OSMetaClass::getMetaClassWithName(name):nullptr;
    bool abi=meta&&meta->getClassSize()==208;OSSafeReleaseNULL(name);
    if(!abi){mrr_touch_stats[0]=(uint32_t)-2;return;}
    void *handle=OSMetaClass::preModLoad(g_kernel_kmod_info.name);
    if(!handle){mrr_touch_stats[0]=(uint32_t)-2;return;}
    mrr_touch_static_init();
    if(OSMetaClass::postModLoad(handle)){mrr_touch_stats[0]=(uint32_t)-2;return;}
    IOService *provider=IOService::getResourceService();
    IOService *device=mrr_touch_allocate();
    bool initialized=device&&device->init();
    bool attached=initialized&&provider&&device->attach(provider);
    bool started=attached&&device->start(provider);
    if(started)device->registerService(kIOServiceSynchronous);
    else {
        if((int)mrr_touch_stats[0]>=0)mrr_touch_stats[0]=(uint32_t)-4;
        if(attached)device->detach(provider);
        OSSafeReleaseNULL(device);
    }
    IOLog("MRR TOUCH init=%u attached=%u started=%u stage=%d\n",initialized,attached,started,(int)mrr_touch_stats[0]);
    // Retain the successful device for this boot, as for the display service.
}

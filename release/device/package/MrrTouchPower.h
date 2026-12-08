// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include "GeniI2c.h"
// Reuse only the bounded RPMh transport from gts/umi. MRR rail names,
// voltages and timing come from MRR common/bringup DTS and Huawei
// MRR/W29_VA/huawei_tp.dtsi + gt8x/gtx8.c. No STM/Novatek configuration.
namespace MrrTouchPower {
struct Ops {
    GeniIo memory; // read/write with absolute physical addresses
    uint64_t (*nowNs)();
    void (*delayUs)(unsigned);
    bool (*maskInterrupts)();
    void (*restoreInterrupts)(bool);
};
static Ops ops;
static bool failed;
static unsigned trace[12]; // step, rc, resource, word, value, TCS, status, cmd-status, irq, DB pointer/version, DRV ID
#define STATIC static
#define CONST const
#define VOID void
#define BIT0 (1u<<0)
#define BIT8 (1u<<8)
#define BIT16 (1u<<16)
#define BIT24 (1u<<24)
#define MAX_UINT32 UINT32_MAX
#ifndef TRUE
#define TRUE true
#define FALSE false
#define MRR_POWER_UNDEF_BOOL
#endif
typedef uint8_t UINT8;typedef uint16_t UINT16;typedef uint32_t UINT32;typedef uint64_t UINT64;
typedef uintptr_t UINTN;typedef bool BOOLEAN;typedef int EFI_STATUS;
enum {EFI_SUCCESS=0,EFI_TIMEOUT=1,EFI_DEVICE_ERROR=2,EFI_INVALID_PARAMETER=3,EFI_UNSUPPORTED=4,
 EFI_NOT_FOUND=5,EFI_ACCESS_DENIED=6,EFI_COMPROMISED_DATA=7,EFI_NOT_READY=8,EFI_ALREADY_STARTED=9};
#define EFI_ERROR(x) ((x)!=EFI_SUCCESS)
#define DEBUG_WARN 0
// Evidence is exported through trace after IRQ state is restored, not IOLog
// while masked. Transport's bounded waits and fail-stop rules are preserved.
#define DEBUG(x) do {} while(0)
static uint32_t MmioRead32(uintptr_t a){return ops.memory.read(ops.memory.ctx,(uint32_t)a);}
static uint16_t MmioRead16(uintptr_t a){return (uint16_t)(MmioRead32(a&~uintptr_t(3))>>((a&2)*8));}
static void MmioWrite32(uintptr_t a,uint32_t v){ops.memory.write(ops.memory.ctx,(uint32_t)a,v);}
static uint64_t GetPerformanceCounter(){return ops.nowNs();}
static uint64_t GetTimeInNanoSecond(uint64_t n){return n;}
static void MicroSecondDelay(unsigned us){ops.delayUs(us);}
static void MemoryFence(){__atomic_thread_fence(__ATOMIC_SEQ_CST);}
static bool SaveAndDisableInterrupts(){return ops.maskInterrupts();}
static void SetInterruptState(bool state){ops.restoreInterrupts(state);}
#include "MrrTouchRpmh.inc"
inline bool prepare(const Ops &o) {
    if(failed)return false;
    ops=o;
    trace[9]=MmioRead32(0xc3f000c);trace[10]=MmioRead32(0x80860000);trace[11]=MmioRead32(0x18220000);
    // This imported transport uses Linux's RSC v2.x layout. Never guess v3.
    if(((trace[11]>>16)&255)!=2){trace[1]=EFI_UNSUPPORTED;failed=true;return false;}
    return true;
}
inline bool vote(unsigned step) {
    // Deliberately allow ONLY the six MRR touch rail requests. PMIC5 LDO
    // HPM7 and voltage millivolts are from qcom-rpmh-regulator.c.
    if(step>=6||failed)return false;
    const unsigned words[]={0,8,4},volts[]={3008,1800};
    unsigned word=words[step%3],value=word==0?volts[step/3]:word==8?7:1;
    trace[0]=step+1;trace[3]=word;trace[4]=value;
    int rc=T970RpmhWrite(step<3?"ldoa13":"ldoc1",word,value);
    trace[1]=rc;trace[2]=mAddress;trace[5]=(unsigned)mTcs;
    trace[6]=MmioRead32(Register(mTcs,STATUS));trace[7]=MmioRead32(Register(mTcs,CMD_STATUS));trace[8]=MmioRead32(TCS_BASE+IRQ_STATUS);
    if(rc)failed=true;
    return rc==0;
}
// One instance owns startup; the MRR selected package has no other RSC DRV2
// writer. Failed/uncertain TCS ownership is retained by the transport and
// initialization stops. Completed enable votes remain active; no disable.
#undef STATIC
#undef CONST
#undef VOID
#undef BIT0
#undef BIT8
#undef BIT16
#undef BIT24
#undef MAX_UINT32
#undef EFI_ERROR
#undef DEBUG_WARN
#undef DEBUG
#ifdef MRR_POWER_UNDEF_BOOL
#undef TRUE
#undef FALSE
#undef MRR_POWER_UNDEF_BOOL
#endif
#undef DB_POINTER
#undef DB_BASE
#undef DB_SIZE
#undef DB_DATA
#undef RSC_BASE
#undef TCS_BASE
#undef TCS_STRIDE
#undef IRQ_ENABLE
#undef IRQ_STATUS
#undef IRQ_CLEAR
#undef CMD_WAIT
#undef CONTROL
#undef STATUS
#undef CMD_ENABLE
#undef CMD_MSGID
#undef CMD_ADDRESS
#undef CMD_DATA
#undef CMD_STATUS
#undef AMC_ENABLE
#undef AMC_TRIGGER
#undef CMD_COMPLETE
#undef WRITE_RESPONSE
#undef TRANSACTION_NS
#undef IRQ_MASK_NS
} // namespace MrrTouchPower

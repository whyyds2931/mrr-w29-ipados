// SPDX-License-Identifier: BSD-2-Clause-Patent
// Panel brightness for the Huawei MatePad Pro 10.8 2021 (MRR-W29), started by BacklightProbe.cpp (boot argument mrr-bl=1).
//
// Hardware, from the live board (mrr_rt8555 module, i2cdetect/i2cget on 2026-11-30):
//
//   panel backlight   two Richtek RT8555 controllers, one per panel half, both at 7-bit I2C address 0x31:
//                       #0  i2c-11, i2c@a8c000, GENI SE base 0xa8c000, enable GPIO10
//                       #1  i2c-2,  i2c@988000, GENI SE base 0x988000, enable GPIO154
//                     Both are 400 kHz and both must be written: the panel is dual-DSI and each controller drives one half.
//                     The live Linux driver mrr_rt8555 is the reference; its two TX/RX pairs are under GENI wrapper 1 and 0.
//   init              11 writes: 00=c3 01=c7 02=92 03=00 08=70 09=7f 0a=04 0b=00 0d=00 0e=00 50=01,
//                     with 08=70 already selecting I2C dimming (the earlier 08=10, then 08=70 sequence was the single-chip guess).
//   level             0x04 = low 8 bits, 0x05[1:0] = high 2 bits: 10 bits, full range 0..1023.
//                     This panel's live ceiling is 910 (mrr_rt8555 brightness_limit, sysfs max_brightness), not 982;
//                     a 0 request means screen off. Both halves must carry the same value.
//
// The GENI I2C engine, clock voting, 1 ms polling, fade stepping and AppleARMBacklight impersonation are copied
// from UniXNU-dby_w09/package/AppleARMBacklight.cpp (LP8556). Only the device constants and the dual-engine state machine differ.
// The class cannot be called AppleARMBacklight: AppleARMPlatform already defines that name; getMetaClass answers that metaclass
// after impersonate(), which is what CoreBrightness checks.
#include <IOKit/IOService.h>
#include <IOKit/IOLib.h>
#include <IOKit/IODeviceMemory.h>
#include <IOKit/IOMemoryDescriptor.h>
#include <IOKit/IOWorkLoop.h>
#include <IOKit/IOTimerEventSource.h>
#include <IOKit/IOPlatformExpert.h>
#include <libkern/c++/OSNumber.h>
#include <libkern/c++/OSDictionary.h>
#include <pexpert/pexpert.h>
#include "GeniI2c.h"
#include "MrrRt8555State.h"
#include "MrrRt8555Pins.h"

// [0] stage (1 mapped, 2 engines ready, 3 published, 4 published as AppleARMBacklight, negative: the step that failed), [1] brightness
// requests, [2] last level written, [3] level read back from engine #0 at start, [4] engine #1 protocol/config, [5] transfer errors,
// [6] last M_IRQ status of a failed transfer, [7] engine #0 protocol/config, [8] engine IF_DISABLE bit 0 and GENI_SCL_COUNTERS when
// prepare failed, [9] last error (GeniI2c.h error, or a setup code), [10] pad bits: 0/1 OK, 2/3 map fail, 4/5 write fail, 6 skipped,
// [11] level read back from engine #1 at start, [12] interrupt mode (0 = polling, fixed on this port), [13] transfer timeouts,
// [14] attach tries, [15] transfers done
extern "C" {extern volatile int32_t native_backlight_stats[16];}
// The last brightness asked for: [0] level, [1] fade in milliseconds; [2] request timer runs, [3] fades begun from a request; [4] interrupts
// with no status bit set, [5] the last status an interrupt saw.
extern "C" {volatile int32_t native_backlight_request[6];}
// Enable CFG before/after and IO for GPIO10,154, then I2C CFG before/after for GPIO60,61,115,116.
extern "C" {volatile uint32_t native_backlight_hw[14];}
namespace {
constexpr uint32_t kEngines = 2;
constexpr uint64_t kGcc = 0x100000;
// Engine #0 is i2c-11 under geniqup@ac0000 (wrapper 1); engine #1 is i2c-2 under geniqup@9c0000 (wrapper 0).
constexpr uint64_t kSe[kEngines] = {0xa8c000, 0x988000};
constexpr uint32_t kGccVote = 0x52008;
// gcc-kona.c: wrap1 core_2x 18, core 19, m_ahb 20, s_ahb 21, s3 25; wrap0 core_2x 6, core 7, m_ahb 8, s_ahb 9, s2 12.
// kona-qupv3.dtsi: i2c@988000 clocks = GCC_QUPV3_WRAP0_S2_CLK (not S3 at 0x98c000).
constexpr uint32_t kVoteBits[kEngines] = {
    (1u << 18) | (1u << 19) | (1u << 20) | (1u << 21) | (1u << 25),
    (1u << 6) | (1u << 7) | (1u << 8) | (1u << 9) | (1u << 12),
};
// The matching halt registers, in gcc-kona.c order: core_2x, core, m_ahb, s_ahb, s3.
constexpr uint32_t kHalt[kEngines][5] = {
    {0x23140, 0x23138, 0x18004, 0x18008, 0x1839c},
    {0x17004, 0x17008, 0x23000, 0x23008, 0x1726c},
};
// TLMM: pinctrl@f100000 has west/south/north at 0x0f100000/0x0f500000/0x0f900000, each 0x300000.
// pinctrl-sm8250.c puts GPIO10 in NORTH (ctl_reg 10*0x1000) and GPIO154 in WEST (154*0x1000);
// both are plain GPIO outputs in the vendor kernel, high before the RT8555 init writes.
constexpr uint64_t kTlmmWest = 0x0f100000, kTlmmSouth = 0x0f500000, kTlmmNorth = 0x0f900000, kTlmmSize = 0x300000;
constexpr uint32_t kTlmmStride = 0x1000, kTlmmCfg = 0x0, kTlmmIo = 0x4;
constexpr uint32_t kTlmmMuxMask = 0x3c, kTlmmOe = 1u << 9;
constexpr uint32_t kTlmmOut = 1u << 1, kTlmmIn = 1u;
constexpr uint8_t kAddress = 0x31;
constexpr uint32_t kMaxLevel = 910, kStepMs = 16, kPollMs = 1, kStepDeadlineMs = 25;
// This board's live paired driver reports max_brightness=910 and brightness_limit=910; 0x04/0x05 read 0xd2/0x00 at
// the current 210. 910 is the vendor ceiling, not the 982 figure copied from a different lcd-kit panel. Exact 0 is left
// alone because the display power path uses it for screen off. The service advertises the same 0..910 it can actually reach.
constexpr uint32_t kPanelMax = 910, kPanelMin = 8;

struct Window {IOMemoryMap *map; volatile uint32_t *va;};
Window gGcc, gSe[kEngines], gTlmmWest, gTlmmSouth, gTlmmNorth;
// The newest brightness asked for: goal << 16 | fade milliseconds, with bit 63 set while the work loop has not taken it.
volatile uint64_t gRequest;

bool mapWindow(Window &w, uint64_t base, uint64_t size) {
    IODeviceMemory *memory = IODeviceMemory::withRange(base, size);
    w.map = memory ? memory->map(kIOMapAnywhere | kIOMapInhibitCache) : nullptr;
    if (memory) memory->release();
    w.va = w.map ? reinterpret_cast<volatile uint32_t *>(w.map->getVirtualAddress()) : nullptr;
    return w.va != nullptr;
}
uint32_t rd(volatile uint32_t *base, uint32_t reg) {return base[reg / 4];}
void wr(volatile uint32_t *base, uint32_t reg, uint32_t value) {base[reg / 4] = value; __asm__ volatile("dsb sy" ::: "memory");}
// Drive one TLMM pin high as a plain GPIO: output latch first, then mux=GPIO + OE; preserve drive strength.
bool drivePadHigh(Window &w, uint32_t pin, const char *name, uint32_t okBit, uint32_t failBit, unsigned record) {
    if (!w.va) return false;
    const uint32_t block = pin * kTlmmStride;
    const uint32_t beforeCfg = rd(w.va, block + kTlmmCfg), beforeIo = rd(w.va, block + kTlmmIo);
    wr(w.va, block + kTlmmIo, beforeIo | kTlmmOut);
    wr(w.va, block + kTlmmCfg, MrrRt8555Pins::gpioOutput(beforeCfg));
    IODelay(100);
    const uint32_t afterCfg = rd(w.va, block + kTlmmCfg), afterIo = rd(w.va, block + kTlmmIo);
    native_backlight_hw[record] = beforeCfg;
    native_backlight_hw[record + 1] = afterCfg;
    native_backlight_hw[record + 2] = afterIo;
    const bool ok = (afterCfg & kTlmmOe) && !(afterCfg & kTlmmMuxMask) &&
                    MrrRt8555Pins::owned(afterCfg) && (afterIo & kTlmmOut);
    native_backlight_stats[10] |= ok ? okBit : failBit;
    IOLog("MrrRt8555: %s pin %u block 0x%x cfg 0x%x -> 0x%x, io 0x%x -> 0x%x, in=%u %s\n",
          name, pin, block, beforeCfg, afterCfg, beforeIo, afterIo, (afterIo & kTlmmIn) ? 1 : 0, ok ? "high" : "FAILED");
    return ok;
}
bool configureI2cPad(Window &w, uint32_t pin, unsigned record) {
    if (!w.va) return false;
    const uint32_t reg = pin * kTlmmStride + kTlmmCfg;
    const uint32_t before = rd(w.va, reg), want = MrrRt8555Pins::i2c(before);
    wr(w.va, reg, want);
    const uint32_t after = rd(w.va, reg);
    native_backlight_hw[record] = before; native_backlight_hw[record + 1] = after;
    constexpr uint32_t mask = MrrRt8555Pins::mux | MrrRt8555Pins::pull | MrrRt8555Pins::drive | MrrRt8555Pins::oe;
    const bool ok = (after & mask) == (1u << 2) && MrrRt8555Pins::owned(after);
    IOLog("MrrRt8555: I2C GPIO%u cfg %x -> %x %s\n", pin, before, after, ok ? "ready" : "FAILED");
    return ok;
}
uint32_t ioRead(void *ctx, uint32_t reg) {return rd(static_cast<volatile uint32_t *>(ctx), reg);}
void ioWrite(void *ctx, uint32_t reg, uint32_t value) {wr(static_cast<volatile uint32_t *>(ctx), reg, value);}
void fail(int step, int error) {native_backlight_stats[9] = error; native_backlight_stats[0] = -step;}
void bump(int index) {native_backlight_stats[index] = native_backlight_stats[index] + 1;}
void setStartLevel(unsigned i, int32_t value) {native_backlight_stats[i ? 11 : 3] = value;}

}  // namespace

class MrrRt8555Backlight : public IOService {
    OSDeclareDefaultStructors(MrrRt8555Backlight)
    struct Engine {GeniI2c bus; MrrRt8555State state; bool usable; uint64_t deadline;};
    Engine engine[kEngines] = {};
    IOWorkLoop *loop = nullptr;
    IOTimerEventSource *fade = nullptr, *tick = nullptr, *request = nullptr;
    uint32_t level = 0, from = 0, to = 0, target = 0;
    uint64_t start = 0, period = 0;
    bool published = false;

    static uint64_t now() {return mach_absolute_time();}
    static uint64_t nowMs() {uint64_t ns = 0; absolutetime_to_nanoseconds(now(), &ns); return ns / NSEC_PER_MSEC;}
    static uint64_t after(uint32_t ms) {uint64_t delta = 0; nanoseconds_to_absolutetime((uint64_t)ms * NSEC_PER_MSEC, &delta); return now() + delta;}
    // The live paired driver mrr_rt8555 advertises BACKLIGHT_RAW 0..910 and writes the requested level
    // straight into 0x04/0x05; it does not apply the CIE curve that upstream rt8555.c uses with its
    // 1023/8..982 range. Follow the driver actually running on this board: identity, with the 8 floor.
    static uint32_t panelLevel(uint32_t brightness) {
        return MrrRt8555State::panelLevel(brightness);
    }

    // Starts the engine's next transfer when it is free.
    void kick(unsigned i) {
        Engine &e = engine[i];
        if (!e.usable || geni_i2c_busy(&e.bus)) return;
        MrrRt8555State::Transfer tx;
        if (!e.state.next(target, published, nowMs(), tx)) return;
        const int rc = tx.readLength ? geni_i2c_start_read_bytes(&e.bus, tx.bytes, tx.length, tx.readLength)
                                     : geni_i2c_start_write_bytes(&e.bus, tx.bytes, tx.length);
        if (rc) {e.state.complete(false, 0, nowMs()); noteFailure(i); return;}
        e.deadline = after(kStepDeadlineMs);
    }
    void noteFailure(unsigned i) {
        const Engine &e = engine[i];
        bump(5);
        native_backlight_stats[6] = (int32_t)e.bus.error_status;
        native_backlight_stats[9] = (int32_t)(i << 8 | e.bus.error);
        native_backlight_stats[13] = (int32_t)e.bus.timeouts;
    }
    // A transfer ended: the next step of the engine's sequence.
    void finished(unsigned i, int result) {
        Engine &e = engine[i];
        const bool wasStarted = e.state.started;
        const bool ok = e.state.complete(result == GeniDone, e.bus.rx, nowMs());
        if (!ok) {
            noteFailure(i);
            if (result == GeniDone) native_backlight_stats[9] = (int32_t)(i << 8 | 0x80); // readback mismatch
        } else bump(15);
        if (!wasStarted && e.state.started) setStartLevel(i, e.state.written);
        if (!published && engine[0].state.started && engine[1].state.started) publishFirst();
        // A successful pair is reported only after both independent readbacks agree.
        native_backlight_stats[2] = published && engine[0].state.written == (int32_t)target &&
                                   engine[1].state.written == (int32_t)target ? (int32_t)target : -1;
        kick(i);
    }
    void advance(unsigned i, uint32_t status) {
        Engine &e = engine[i];
        if (!geni_i2c_busy(&e.bus)) return;
        const int result = geni_i2c_event(&e.bus, status);
        if (result != GeniPending) finished(i, result);
    }
    void armTick() {
        bool busy = false;
        for (const Engine &e : engine)
            if (e.usable && (geni_i2c_busy(&e.bus) || e.state.needsWork(target, published))) {busy = true; break;}
        if (!busy) {tick->cancelTimeout(); return;}
        // Polling only: a brightness transaction is a handful of bytes and 1 ms polling costs far less than an interrupt
        // source per controller, and it removes the single-engine gIrqStatus shared between the two engines.
        tick->setTimeoutMS(kPollMs);
    }
    // The work loop's view of both engines: each status register itself, then each deadline.
    void service() {
        for (unsigned i = 0; i < kEngines; ++i) {
            const uint32_t direct = rd(gSe[i].va, GENI_M_IRQ_STATUS);
            if (direct) wr(gSe[i].va, GENI_M_IRQ_CLEAR, direct);
            if (direct) advance(i, direct);
            Engine &e = engine[i];
            if (geni_i2c_busy(&e.bus) && now() >= e.deadline) {
                const int result = geni_i2c_timeout(&e.bus);
                native_backlight_stats[13] = (int32_t)e.bus.timeouts;
                if (result != GeniPending) finished(i, result);
                else e.deadline = after(kStepDeadlineMs);
            }
            kick(i); // includes delayed retries even when neither engine is busy
        }
        armTick();
    }
    // A brightness request on the work loop (setProperties arms this timer at once): the newest one asked for, if not yet taken.
    static void requestFired(OSObject *owner, IOTimerEventSource *) {
        MrrRt8555Backlight *self = static_cast<MrrRt8555Backlight *>(owner);
        if (!self) return;
        native_backlight_request[2] = native_backlight_request[2] + 1;
        const uint64_t request = __atomic_exchange_n(&gRequest, 0ull, __ATOMIC_ACQUIRE);
        if (request >> 63) {native_backlight_request[3] = native_backlight_request[3] + 1; self->beginFade((uint32_t)(request >> 16) & 0xffff, (uint32_t)request & 0xffff);}
    }
    static void tickFired(OSObject *owner, IOTimerEventSource *) {
        if (MrrRt8555Backlight *self = static_cast<MrrRt8555Backlight *>(owner)) self->service();
    }
    void setLevel(uint32_t value) {
        target = panelLevel(value);
        native_backlight_stats[2] = -1;
        for (unsigned i = 0; i < kEngines; ++i) kick(i);
        armTick();
    }
    static void fadeStep(OSObject *owner, IOTimerEventSource *sender) {
        MrrRt8555Backlight *self = static_cast<MrrRt8555Backlight *>(owner);   // see impersonate()
        if (!self) return;
        const uint64_t elapsed = now() - self->start;
        uint32_t next = self->to;
        if (elapsed < self->period)
            next = (uint32_t)((int64_t)self->from + ((int64_t)self->to - (int64_t)self->from) * (int64_t)elapsed / (int64_t)self->period);
        if (next != self->level) {self->setLevel(next); self->level = next;}
        if (next != self->to) sender->setTimeoutMS(kStepMs);
    }
    // On the work loop: a fade from the level now shown to goal.
    void beginFade(uint32_t goal, uint32_t milliseconds) {
        fade->cancelTimeout();
        from = level;
        to = goal;
        start = now();
        nanoseconds_to_absolutetime((uint64_t)milliseconds * NSEC_PER_MSEC, &period);
        fadeStep(this, fade);
    }
    static IOReturn begin(OSObject *owner, void *, void *, void *, void *) {
        MrrRt8555Backlight *self = static_cast<MrrRt8555Backlight *>(owner);   // see impersonate()
        if (!self) return kIOReturnBadArgument;
        for (unsigned i = 0; i < kEngines; ++i) self->kick(i);
        if (!self->published && self->engine[0].state.started && self->engine[1].state.started) self->publishFirst();
        self->armTick();
        return kIOReturnSuccess;
    }
    void publish(uint32_t value) {
        OSDictionary *brightness = OSDictionary::withCapacity(3), *parameters = OSDictionary::withCapacity(1);
        OSNumber *min = OSNumber::withNumber(0ULL, 32), *max = OSNumber::withNumber(kMaxLevel, 32), *current = OSNumber::withNumber(value, 32);
        if (brightness && parameters && min && max && current) {
            brightness->setObject("min", min); brightness->setObject("max", max); brightness->setObject("value", current);
            parameters->setObject("brightness", brightness);
            setProperty("IODisplayParameters", parameters);
        }
        OSSafeReleaseNULL(min); OSSafeReleaseNULL(max); OSSafeReleaseNULL(current); OSSafeReleaseNULL(brightness); OSSafeReleaseNULL(parameters);
    }
    // The service presents itself as AppleARMBacklight (AppleARMPlatform's class, loaded but without a device on this board): its
    // vtable is copied and getMetaClass (slot 7) answers that metaclass. IOObjectConformsTo and the sandbox both go through it: the
    // sandbox decides iokit-set-properties by walking getMetaClass's superclass chain by name, and backboardd's profile lets it set
    // the brightness keys on AppleARMBacklight only (int-275: "deny iokit-set-properties iokit-class:ShengBacklight property:FadePeriod").
    // AppleARMBacklight and IOService stay in that chain, so OSDynamicCast to IOService works; to MrrRt8555Backlight it does not, which is
    // why the event source actions cast statically. No loaded kext looks this class up (AppleSPU, AppleEmbeddedLightSensor and
    // AppleM68Buttons do, and are not part of this kernel), and the service is never freed.
    static inline const OSMetaClass *gAppleClass = nullptr;
    static inline bool gImpersonating = false;
    static const OSMetaClass *appleMetaClass(const OSMetaClassBase *) {return gAppleClass;}
    bool impersonate() {
        enum {kSlots = 320, kGetMetaClass = 7};
        const OSSymbol *name = OSSymbol::withCString("AppleARMBacklight");
        gAppleClass = name ? OSMetaClass::getMetaClassWithName(name) : nullptr;
        OSSafeReleaseNULL(name);
        if (!gAppleClass) return false;
#if __has_feature(ptrauth_calls)
        // arm64e: the vtable pointer and its entries are signed, so a copied vtable would not authenticate. getMetaClass itself
        // answers the AppleARMBacklight metaclass once this flag is set (its definition below the class).
        __atomic_store_n(&gImpersonating, true, __ATOMIC_RELEASE);
        return true;
#endif
        uintptr_t *copy = static_cast<uintptr_t *>(IOMalloc(kSlots * sizeof(uintptr_t)));
        if (!copy) return false;
        memcpy(copy, *reinterpret_cast<uintptr_t **>(this), kSlots * sizeof(uintptr_t));
        copy[kGetMetaClass] = reinterpret_cast<uintptr_t>(&appleMetaClass);
        __asm__ volatile("dmb ish" ::: "memory");
        *reinterpret_cast<uintptr_t **>(this) = copy;
        return true;
    }
    // Both controllers completed initialization and their level reads.
    void publishFirst() {
        published = true;
        const int32_t read = native_backlight_stats[3];
        level = to = read > 0 ? (uint32_t)read : kMaxLevel / 2;
        if (level > kPanelMax) level = to = kPanelMax;
        target = panelLevel(level);
        // No engine may write the default zero target while the other is still initializing.
        for (unsigned i = 0; i < kEngines; ++i) kick(i);
        // CoreBrightness finds the backlight by backlight-control = true and takes it for the built-in display's only when
        // IOObjectConformsTo(service, "AppleARMBacklight") holds (CBDisplayContaineriOS findBacklight). Only for the built-in display
        // does CoreBrightness start the libEDR server (com.apple.libEDR.Notification) that QuartzCore's IOMFBServer sends to
        // synchronously once backlight-control makes CADeviceHasBacklight true. int-236 published backlight-control without the
        // conformance: the server never started, the send blocked with the display server lock held and the screen stopped updating.
        // mrr-bl-control=0 leaves both out.
        uint32_t control = 1;
        PE_parse_boot_argn("mrr-bl-control", &control, sizeof control);
        // backboardd's sandbox profile refuses FadePeriod on this service (int-276), and CoreBrightness sends it with every brightness:
        // the grant (patches/xnu/zzwb-native-sandbox-grant-set-properties.patch) lets backboardd alone set its properties, which
        // setProperties checks itself.
        if (control == 1 && impersonate()) {setProperty("NativeSandboxGrantProcess", "backboardd"); setProperty("backlight-control", true);}
        const bool impersonated = control == 1 && gAppleClass;
        publish(level);
        registerService();
        native_backlight_stats[0] = impersonated ? 4 : 3;
    }
public:
    bool startBacklight(const bool usable[kEngines]) {
        loop = IOWorkLoop::workLoop();
        fade = IOTimerEventSource::timerEventSource(this, &MrrRt8555Backlight::fadeStep);
        tick = IOTimerEventSource::timerEventSource(this, &MrrRt8555Backlight::tickFired);
        request = IOTimerEventSource::timerEventSource(this, &MrrRt8555Backlight::requestFired);
        if (!loop || !fade || !tick || !request) return false;
        if (loop->addEventSource(fade) || loop->addEventSource(tick) || loop->addEventSource(request)) return false;
        // Power the two RT8555 halves before the first I2C write.  These are the same pins the Linux module drives
        // (GPIO10 north, GPIO154 west).  If a mapping fails, keep going: ABL usually leaves both high and a boot
        // without the write is still better than refusing the only backlight service.
        native_backlight_stats[10] = 0;
        uint32_t pads = 1;
        PE_parse_boot_argn("mrr-bl-pads", &pads, sizeof pads);
        if (pads) {
            if (mapWindow(gTlmmNorth, kTlmmNorth, kTlmmSize)) {
                drivePadHigh(gTlmmNorth, 10, "GPIO10", 1u << 0, 1u << 4, 0);
                const bool sda = configureI2cPad(gTlmmNorth, 115, 10);
                const bool scl = configureI2cPad(gTlmmNorth, 116, 12);
                if (!sda || !scl) native_backlight_stats[10] |= 1u << 8;
            }
            else native_backlight_stats[10] |= 1u << 2;
            if (mapWindow(gTlmmWest, kTlmmWest, kTlmmSize))
                drivePadHigh(gTlmmWest, 154, "GPIO154", 1u << 1, 1u << 5, 3);
            else native_backlight_stats[10] |= 1u << 3;
            if (mapWindow(gTlmmSouth, kTlmmSouth, kTlmmSize)) {
                const bool sda = configureI2cPad(gTlmmSouth, 60, 6);
                const bool scl = configureI2cPad(gTlmmSouth, 61, 8);
                if (!sda || !scl) native_backlight_stats[10] |= 1u << 7;
            } else native_backlight_stats[10] |= 1u << 9;
            IOSleep(30);  // mrr_rt8555 waits 30 ms after both enables before its first I2C write
        } else {
            native_backlight_stats[10] |= 1u << 6;  // mrr-bl-pads=0: leave ABL's state alone
        }
        for (unsigned i = 0; i < kEngines; ++i) {
            const GeniIo io = {ioRead, ioWrite, (void *)gSe[i].va};
            uint32_t config = 0;
            engine[i].usable = usable[i] && geni_i2c_prepare(&engine[i].bus, &io, kAddress, &config) == 0;
            if (i == 1) native_backlight_stats[4] = (int32_t)config; else native_backlight_stats[7] = (int32_t)config;
            // Why prepare() refused, when it did: it checks the I2C firmware revision, the clock enable bit, the interface-disable
            // bit and the SCL counters, and reports all four through one -1. The first two are in config above; these are the other two.
            if (!engine[i].usable) native_backlight_stats[8] = (int32_t)((rd(gSe[i].va, GENI_IF_DISABLE) & 1u) | (rd(gSe[i].va, GENI_SCL_COUNTERS) ? 2u : 0u));
            setStartLevel(i, -1);
        }
        if (!engine[0].usable || !engine[1].usable) return false;
        native_backlight_stats[0] = 2;
        loop->runAction(&MrrRt8555Backlight::begin, this);
        return true;
    }
    IOReturn setProperties(OSObject *properties) override {
        OSDictionary *dictionary = OSDynamicCast(OSDictionary, properties);
        if (!dictionary) return kIOReturnBadArgument;
        OSNumber *brightness = OSDynamicCast(OSNumber, dictionary->getObject("brightness"));
        if (!brightness) return kIOReturnSuccess;
        OSNumber *fadePeriod = OSDynamicCast(OSNumber, dictionary->getObject("FadePeriod"));
        const int32_t requested = (int32_t)brightness->unsigned32BitValue();
        uint32_t goal = requested < 0 ? 0 : (uint32_t)requested;
        if (goal > kPanelMax) goal = kPanelMax;
        // The floor lives here and only here. The service advertises 0..910, which is the live ceiling reported by
        // mrr_rt8555 (max_brightness=910); 0 is left alone because the display power path uses it for screen off.
        // The panel's 8..910 floor is applied by panelLevel(), not by the advertised range.
        if (goal && goal < kPanelMin) goal = kPanelMin;
        uint64_t milliseconds = fadePeriod ? ((uint64_t)fadePeriod->unsigned32BitValue() * 1000) >> 16 : 0;
        if (milliseconds > 5000) milliseconds = 5000;
        bump(1);
        native_backlight_request[0] = (int32_t)goal;
        native_backlight_request[1] = (int32_t)milliseconds;
        // Handed to the work loop without waiting for it (a runAction here blocks backboardd's brightness thread on the work loop's
        // gate; int-277 got 53 requests in the first 41 s and none after): a newer request replaces one not yet taken. The request timer, not
        // the interrupt source, carries it: int-278 signalled the interrupt source for 345 requests and wrote none.
        __atomic_store_n(&gRequest, 1ull << 63 | (uint64_t)goal << 16 | milliseconds, __ATOMIC_RELEASE);
        request->setTimeoutUS(1);
        publish(goal);
        return kIOReturnSuccess;
    }
};
#if __has_feature(ptrauth_calls)
// OSDefineMetaClassAndStructors(MrrRt8555Backlight, IOService) with getMetaClass answering the AppleARMBacklight metaclass after impersonate().
MrrRt8555Backlight::MetaClass MrrRt8555Backlight::gMetaClass;
const OSMetaClass * const MrrRt8555Backlight::metaClass = &MrrRt8555Backlight::gMetaClass;
const OSMetaClass * const MrrRt8555Backlight::superClass = &IOService::gMetaClass;
MrrRt8555Backlight::MrrRt8555Backlight(const OSMetaClass *meta) : IOService(meta) {}
MrrRt8555Backlight::~MrrRt8555Backlight() {}
const OSMetaClass *MrrRt8555Backlight::getMetaClass() const
{
    return __atomic_load_n(&gImpersonating, __ATOMIC_ACQUIRE) && gAppleClass ? gAppleClass : &gMetaClass;
}
OSMetaClassConstructorInit(MrrRt8555Backlight, IOService, )
OSDefineDefaultStructors(MrrRt8555Backlight, IOService)
#else
OSDefineMetaClassAndStructors(MrrRt8555Backlight, IOService)
#endif

// Called by BacklightProbe.cpp once this file's classes are registered (its static initializer runs between preModLoad and postModLoad).
// The service starts with the engine's level read in flight and publishes itself when it is answered.
extern "C" void mrr_rt8555_backlight_start(void) {
    if (!mapWindow(gGcc, kGcc, 0x60000)) {fail(1, -12); return;}
    for (unsigned i = 0; i < kEngines; ++i)
        if (!mapWindow(gSe[i], kSe[i], 0x4000)) {fail(1, -12); return;}
    native_backlight_stats[0] = 1;
    // One vote covers both QUP wrappers; each engine needs its own branch group running before its first register read.
    uint32_t vote = rd(gGcc.va, kGccVote);
    for (unsigned i = 0; i < kEngines; ++i) vote |= kVoteBits[i];
    wr(gGcc.va, kGccVote, vote);
    for (unsigned i = 0; i < kEngines; ++i) {
        for (uint32_t halt : kHalt[i]) {
            // The AHB branches run under hardware clock gating (HW_CTL, bit 1 of the branch register): their CLK_OFF bit says off while the
            // bus is idle, so, as clk-branch.c does in that mode, they are not waited for.
            if (rd(gGcc.va, halt) & (1u << 1)) continue;
            unsigned us = 0;
            while ((rd(gGcc.va, halt) & (1u << 31)) && us < 200) {IODelay(1); ++us;}
            if (us == 200) {fail(2, (int)halt); return;}
        }
    }
    const bool usable[kEngines] = {true, true};
    MrrRt8555Backlight *backlight = OSTypeAlloc(MrrRt8555Backlight);
    if (!backlight || !backlight->init() || !backlight->attach(IOService::getPlatform()) || !backlight->startBacklight(usable)) {
        if (backlight) backlight->release();
        fail(3, -19); return;
    }
    backlight->release();
}

// SPDX-License-Identifier: BSD-2-Clause-Patent
// Nonblocking RT8555 sequencing, shared by the driver and host fault tests.
// Registers/protocol: MRR's tested drivers/mrr-rt8555/mrr_rt8555.c,
// RT8555 DS8555-01 pp.7,15. Scheduling delays are software retry policy.
#pragma once
#include <stdint.h>

struct MrrRt8555State {
    enum Step { Init, InitialRead, Dimming, Write, Verify, Idle } step = Init;
    struct Transfer { uint8_t bytes[3]; unsigned length, readLength; };
    unsigned initIndex = 0, failures = 0;
    bool started = false, pending = false;
    int32_t written = -1;
    uint32_t sending = 0;
    uint8_t upper = 0;
    uint64_t retryAt = 0;

    static uint32_t panelLevel(uint32_t value) {
        if (!value) return 0;
        if (value > 910) value = 910;
        if (value < 8) value = 8;
        // Vendor flicker-code workaround, also used by the tested Linux driver.
        if (!(value & 15) || (value & 255) == 255) --value;
        return value;
    }
    static uint32_t decode(uint32_t rx) { return (rx & 255) | (((rx >> 8) & 3) << 8); }
    bool needsWork(uint32_t target, bool pairReady) const {
        return !started || (pairReady && (step != Idle || written != (int32_t)target));
    }
    bool next(uint32_t target, bool pairReady, uint64_t ms, Transfer &tx) {
        if (pending || ms < retryAt || !needsWork(target, pairReady)) return false;
        if (started && !pairReady) return false;
        static const uint8_t init[][2] = {
            {0x00,0xc3},{0x01,0xc7},{0x02,0x92},{0x03,0x00},{0x08,0x70},
            {0x09,0x7f},{0x0a,0x04},{0x0b,0x00},{0x0d,0x00},{0x0e,0x00},{0x50,0x01}
        };
        tx = {};
        if (step == Idle) { sending = target; step = Dimming; }
        switch (step) {
        case Init:
            tx.bytes[0] = init[initIndex][0]; tx.bytes[1] = init[initIndex][1]; tx.length = 2; break;
        case InitialRead: case Verify:
            tx.bytes[0] = 4; tx.length = 1; tx.readLength = 2; break;
        case Dimming:
            tx.bytes[0] = 8; tx.bytes[1] = 0x70; tx.length = 2; break;
        case Write:
            // One contiguous write latches both brightness bytes. Preserve 0x05[7:2].
            tx.bytes[0] = 4; tx.bytes[1] = sending & 255;
            tx.bytes[2] = upper | ((sending >> 8) & 3); tx.length = 3; break;
        default: return false;
        }
        pending = true;
        return true;
    }
    // Returns false on bus failure OR a readback mismatch; never claims success early.
    bool complete(bool ok, uint32_t rx, uint64_t ms) {
        pending = false;
        if (step == Verify && ok && decode(rx) != sending) ok = false;
        if (!ok) {
            if (failures < 10) ++failures;
            retryAt = ms + failures * 100; // bounded backoff, no sleep on the work loop
            if (started) { written = -1; step = Idle; }
            return false;
        }
        retryAt = 0;
        switch (step) {
        case Init: if (++initIndex == 11) step = InitialRead; break;
        case InitialRead:
            upper = (rx >> 8) & 0xfc; written = decode(rx);
            started = true; step = Idle; failures = 0; break;
        case Dimming: step = Write; break;
        case Write: step = Verify; break;
        case Verify:
            written = sending; upper = (rx >> 8) & 0xfc;
            step = Idle; failures = 0; break;
        default: break;
        }
        return true;
    }
};

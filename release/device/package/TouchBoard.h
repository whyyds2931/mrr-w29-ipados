// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include <stdint.h>
// MRR-W29 only. Sources: mainline sm8250.dtsi, gcc-sm8250.c,
// pinctrl-sm8250.c and this board's common/bringup DTS. See docs/16-r25.
namespace MrrTouchBoard {
constexpr uint64_t gcc=0x100000, se=0xa94000, tlmmSouth=0xf500000;
constexpr unsigned gccSize=0x60000,seSize=0x4000,tlmmSize=0x300000;
constexpr unsigned vote=0x52008,voteBits=(15u<<18)|(1u<<27);
constexpr unsigned halts[]={0x23140,0x23138,0x18004,0x18008,0x185fc};
constexpr unsigned sda=36,scl=37,reset=38,irq=39,address=0x5d;
constexpr unsigned width=1600,height=2560;
}

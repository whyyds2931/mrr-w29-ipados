// SPDX-License-Identifier: BSD-2-Clause-Patent
#pragma once
#include <stdint.h>
// Sources: pinctrl-sm8250.c PINGROUP + pinctrl-msm.c msm_pinmux_set_mux.
// EGPIO_ENABLE=1 claims TLMM ownership when PRESENT=1; zero hands it away.
namespace MrrRt8555Pins {
constexpr uint32_t mux = 0x3c, pull = 3, drive = 7u << 6, oe = 1u << 9;
constexpr uint32_t present = 1u << 11, enable = 1u << 12;
constexpr uint32_t claim(uint32_t cfg) { return (cfg & present) ? cfg | enable : cfg; }
constexpr uint32_t gpioOutput(uint32_t cfg) { return claim((cfg & ~(mux | pull)) | oe); }
// kona-pinctrl.dtsi: qup2 GPIO115/116 and qup11 GPIO60/61, 2mA, bias-disable.
// Both groups have their QUP function in slot1; drive field 0 encodes 2mA.
constexpr uint32_t i2c(uint32_t cfg) { return claim((cfg & ~(mux | pull | drive | oe)) | (1u << 2)); }
constexpr bool owned(uint32_t cfg) { return !(cfg & present) || (cfg & enable); }
}

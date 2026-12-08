# r38 A650 byte access using aligned word operations

Status: hardware byte qualification failed; see result below.

The r37 typed-R8 experiment failed real GPU readback (5506/10240 first round).
Do not claim native storage8 or Metal compositing works. r38 reuses Mesa's
nir_lower_mem_access_bit_sizes pass: loads extract bytes from aligned 32-bit
words; stores use masked atomic AND/OR, preserving concurrent adjacent stores.
The R8 descriptor is used only for RESINFO exact byte bounds, never byte data.

Before conversion, byte vectors are scalarized and each byte is guarded against
the exact descriptor size. Out-of-range stores are dropped and loads return0.
R32 descriptor range includes the final containing word; actual array lengths
come from the original R8 byte range. The IR3 four-times-size convention is
cancelled after multiplication, valid for A650's maximum128MiB buffer range.
Existing descriptor-array, nonuniform access and dynamic descriptor paths remain.

The on-device shader keeps the previous signed/unsigned/vector/neighbor checks,
cross-checks R8 against R32 data, and now uses a259-byte dynamic range. It checks
array length, last valid byte, and a discarded store/zero read immediately past
the range within the same final word. Full per-buffer mismatch details survive
in refusal telemetry. All20,480 bytes must match before Metal can open.

The new compiler pass has a native NIR test harness extracted directly from the
actual modified tu_shader.cc and pinned IR3 size pass. It validates NIR, vector
and sparse write masks, partial-word boundaries, offset overflow, exact array
length and zero results from out-of-range loads. Results will be recorded below.

No new hardware register constants; MRR Linux clocks/power/mapping unchanged.
No claim that compiler tests establish A650 execution or system compositing.


## Validation and ready image

- Native NIR tests:8/8 passed, with assertions and nir_validate_shader enabled.
  Code under test is extracted from the actual modified tu_shader.cc and pinned
  IR3 size conversion; no replacement implementation. See .scratch/r38-nir-tests.log.
- iOS Turnip and Metal frontend compiled and linked; all SPIR-V shaders validated.
- Recorded Mesa patches reverse-check passed; exact-source cache identity regenerated.
- Final168-entry IOAcceleratorES ABI audit, FAT/EFI/menu/buttons, ADT, argument
  limits, trust and actual signed code-page hashes all passed.
- Final plugin contains the exact validated SPIR-V and byte qualification gate.
- Image:H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-byte32-r38.img
- Bytes:218103808; SHA256:994a86e3638dd11f608766cfe56449a26c36133134db7ea5c9e25cfd6b69bf08
- Kernel:951c8c9c4298583d8ab13c48505a98c837e007ccb483670e1448b646fe95a176 (same as r36/r37).
- Boot arguments:778; worst case:937<1000.
- Actual r38 GPU execution and Metal system scanout:pending. Only preload may be flashed.


## r38 hardware result (2026-12-05)

USB COM31 recovered; HELLO and six STATUS replies succeeded, USB errors/rejections0.
Capture `.scratch/mrr-live-20261205-040918`: 333814bytes, SHA256 72658efe72e8168c3b6e7a1b8766cc855d83d3e66e1c8ae184b2a8797d9f306d.
GPU sub6/6 retired. BYTE8 first round8730/10240 correct (two-round denominator20480), stage9.
Per-buffer good counts1984/1792/2045/1087/1822. First mismatches: b0[1]30->fe;
b1[1]1e->a5; b2[0x100]1c->a5; b3[0]a5->7f; b4[0x120]2f->a5.
A later mediaserverd client failed enumeration (setup4/vk=-3); it does not erase the completed test's failure.
Coherent4/4 and UEFI24/1/0 remain good. Metal handoff offers0/done0; CPU copies6/6.
SpringBoard/backboardd are present; watchdogd SIGTRAP persists. Metal acceleration is not qualified.

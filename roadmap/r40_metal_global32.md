# r40 A650 bounded global storage candidate

Status: flashed; hardware qualification failed; see result below.

r39 completed six GPU tasks but failed8535/10240 first-round bytes. Recorded
lengths256/512/32 differ from2048/2048/259, while push constants and the first
input byte/word agree. This does not establish one exact hardware root cause.

r40 uses Mesa's existing SSBO-to-global machinery for all A650 opted-in storage
accesses. Shader constants carry descriptor-set base addresses; descriptor words
11/12 contain the exact buffer VA and word13 its unrounded byte range. Dynamic
binds use Mesa's existing VA adjustment. A650 never emits RESBASE (A7xx-only)
or RESINFO for these accesses. Every original scalar load/store/atomic is
guarded with an overflow-safe exact-range check before byte stores expand into
masked word atomics. Invalid accesses return0/drop writes; the valid byte at
the end of a partial word remains accessible. Native global access alignment
and write masks are preserved. No new hardware register values or kernel changes.

The20,480-byte real qualification remains mandatory before Metal opens. No
claim of successful acceleration until actual GPU readback and scanout pass.


## Build validation

- Actual NIR lowering regression:15/15, including exact partial-tail bounds, shifted offsets, null range, sparse masks and Mesa SSBO-to-global conversion. These are compiler tests, not GPU execution evidence.
- Official iOS Turnip and Metal frontend builds passed; unchanged Rust bridge reused only after identity checks.
- SPIR-V validation, recorded Mesa patch reverse-check,168-entry accelerator ABI, FAT/EFI/menu/buttons, ADT, boot arguments, signed code pages and packaged trust all passed.
- Final plugin contains the exact validated shader and diagnostic/oracle markers.
- Image:payload-mrr-w29-a650-metal-global32-r40.img
- Bytes:218103808; SHA256:39135afdf9197fa651ba53c0c54d3119ede4329f4a7f39d6f1a20c1a97fb6f47
- Kernel:951c8c9c4298583d8ab13c48505a98c837e007ccb483670e1448b646fe95a176 (unchanged from r36).
- Boot arguments:780; worst case:939<1000.
- Hardware result:pending. Only preload may be written.


## Hardware result: qualification failed (2026-12-05)

Only preload flashed to UDT6R21714000933/kona; send4.561s and write1.127s both OKAY. Reboot recovery succeeded.
Capture `.scratch/mrr-live-20261205-053103`:240 seconds on COM31, 375479 bytes, SHA256:2df830c76b829bf8c798bda390f347b975493b7ceb2c03699b525a6daf462f4c. HELLO and seven STATUS replies OK, USB errors/rejections0.

The first completed BYTE8 round reports8422/10240 matching bytes (telemetry20480 is the two-round denominator), setup0, vk0, stage9, pending0. GPU submissions6/6 retired. Buffer good counts2048/1760/1793/1028/1793; first mismatches b1[1]1e→a5, b2[3]8b→a5, b3[4]0b→a5, b4[0x103]18→a5. All eight facts words remained0xa5a5a5a5. These observations indicate missing expected writes, not successful execution; do not treat matching untouched bytes as work completed.

The complete initial detail snapshot is retained at console lines1140–1144 and repeated before a later client overwrites it with setup4/vk=-3. Later zero facts belong to that setup failure. GPU handoff offers0/done0. SpringBoard and backboardd run; Metal composition remains unqualified. FSR0x400 by itself is the context format bit, not evidence of a new translation fault (as documented in the T970 reference).

User requested renewed comparison with the complete working A650 reference. The gts7xlwifi main2/main7 documentation establishes system composition on A650 with an earlier userspace stack; current MRR uses a newer translator. Prioritize a matched-stack and carry comparison before further experimental byte-lowering variants.

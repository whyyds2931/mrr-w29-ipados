# r39 A650 R32 bounds descriptor

Status: flashed; hardware qualification failed; see result below.

r38 completed GPU work but failed8730/10240 first-round bytes. R8 bounds remain
unqualified on A650; the exact root cause of the input-buffer corruption is not
yet established. This candidate removes the remaining R8 hardware dependency:
slot1 uses R32 with one query element per logical byte. It is RESINFO-only;
all data uses slot0's aligned R32 path and masked atomics. The existing IR3
size conversion is cancelled as before. No A7xx instructions or new MRR register
values are introduced. Descriptor arrays and dynamic offset bindings are retained.

The real test also records push constants, actual source/destination/dynamic array
lengths, the first byte and its R32 word in an unused32-byte portion of the output.
Those bytes are checked against the CPU oracle as part of the same20480-byte gate.
This change is a hardware candidate, not proof of working Metal compositing.

Byte lowering now runs after IR3 finalization/load-store vectorization, just before descriptor selection, so it sees the final access sizes. The IR3 size-to-byte conversion happens later in variant lowering.


## Build validation

- Actual NIR lowering regression:9/9, including descriptor-index preservation.
- Official iOS Turnip and Metal frontend builds passed; unchanged Rust bridge reused only after identity checks.
- SPIR-V validation, recorded Mesa patch reverse-check,168-entry accelerator ABI, FAT/EFI/menu/buttons, ADT, boot arguments, signed code pages and packaged trust all passed.
- Final plugin contains the exact validated shader and diagnostic/oracle markers.
- Image:payload-mrr-w29-a650-metal-bounds32-r39.img
- Bytes:218103808; SHA256:c6c179a1f168e6112c760d055306b69048a06bbad5b05256f4d38b51df506875
- Kernel:951c8c9c4298583d8ab13c48505a98c837e007ccb483670e1448b646fe95a176 (unchanged from r36-r38).
- Boot arguments:780; worst case:939<1000.
- Hardware result:pending. Only preload may be written.


## Hardware result: failed qualification

Only preload was flashed to UDT6R21714000933/kona (sending4.566s, writing0.859s, both OKAY); reboot recovery succeeded.
Capture `.scratch/mrr-live-20261205-044248` lasted240seconds, COM31, 388374bytes. SHA256:a27196c2e905234dc6b742a29ebfb6f55074d9bc570563da7e861e3cbea720c9. HELLO and seven STATUS replies succeeded, USB errors/rejections0.

BYTE8 first round8535/10240 correct (the telemetry denominator20480 is the complete two-round test), stage9, pending0. GPU sub6/6 retired; coherent4/4; Metal handoff offers0/done0.
One retained detail row reports `facts src=0 dst=1 salt=19 len=256/512/32 first=b word=7a55300b`; the CPU oracle expects lengths2048/2048/259. The first byte and R32 input word agree.
The multirow failure snapshot was concurrently overwritten by a later setup4/vk=-3 client failure: do not treat its mixed per-buffer rows as one coherent result.
SpringBoard/backboardd are running; watchdogd SIGTRAP persists. Hardware Metal composition remains unqualified.

The host now builds pinned Mesa's full IR3 compiler. A minimal query fixture through ir3_finalize_nir, the actual A650 byte pass and ir3_shader_create_variant verifies the size conversion becomes a mask, with no extra divide. This is not the full application's shader nor evidence of successful GPU execution. The full SPIR-V shows byte array strides1 and vector stride4.

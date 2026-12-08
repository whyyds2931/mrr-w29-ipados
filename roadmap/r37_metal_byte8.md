# r37 A650 byte storage candidate

Status: flashed; GPU byte task retired but readback failed. Metal was not published.

## Evidence and scope

r36 real hardware passed cached coherent mapping (4/4 twice, repeated views
1/1), but Metal rejected `storageBuffer8BitAccess`. No compositor handoff was
observed. gts7xlwifi main2 has actual A650 compositor submission records and
uses the same Mesa 85fda3b baseline with older translator 555b13d; MRR uses
87a869f. Reference raw core pins retrieved from 62be7bc are retained in .scratch.

The A650-specific trial uses existing IR3 typed R8 scalar operations and a
R32+R8 descriptor layout. It does not enable isam.v, 16-bit storage, unrelated
drivers, or copy Samsung hardware values. Mesa edits are recorded in
patches/mesa/turnip-darwin-a650-storage8-test.patch and the compiler pin manifest.
The capability is opt-in, not a default change for every A650.

Before runtime open, the frontend requires two real compute rounds with full
20,480-byte CPU readback, including input/guard bytes. Failures preserve a full
reason and return no Metal device. Timeout keeps pending GPU resources alive.

Known limits: the test is not Vulkan CTS. It covers valid byte accesses, uniform
descriptor-array indexing and dynamic offsets; does not prove all nonuniform,
robust out-of-bounds or graphics-stage cases. System scanout remains unverified.

r36 signed plugin, Turnip and flashable image preserved for rollback. Only
preload is in scope for flashing after final EFI, ABI, trust and content audit.


## Build and final image verification

- iOS Turnip build: passed, full recorded Mesa patch reverse-check passed.
- Smoke shaders including byte test: compiled and spirv-val passed.
- iOS Metal frontend: compiled and real 4 KiB code-signature pages verified.
- Unchanged Rust bridge reused only after identity checks; no translator edits.
- Kernel hash: 951c8c9c4298583d8ab13c48505a98c837e007ccb483670e1448b646fe95a176 (identical to r36).
- Exact IOAcceleratorES 168-entry ABI check passed against the final kernel.
- Final FAT/EFI, menu (10 seconds/r33 keys), ADT, argument limit, addon and
  trust/signature readback passed. Both final binaries contain the experiment
  markers; final plugin contains the exact validated byte-test SPIR-V.
- Image: H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-byte8-r37.img
- Image bytes: 218103808; SHA256: 7d16ded2d9a217c2b4c4ced4eb35c6b5a7679a62b2147e2cc847c78fce9d0e5a
- Boot arguments: 777 bytes; with runtime maximum:
  936 < 1000.
- Actual A650 byte execution and Metal system scanout: **not yet tested**.
  Ready to flash preload only after device enters fastboot.

The test also compares R8 reads against R32 reads of the same bytes and reads
signed/vector byte values before writing. Cache UUID includes storage8 mode.


## r37 real hardware result — failed qualification

Flashed preload 2026-12-05: Sending 4.547s, Writing 1.360s, both OKAY; reboot
recovery OKAY. Capture `.scratch/mrr-live-20261205-034112` is 313612 bytes,
SHA256 1b42634c24fe5d8d8902feff41f013d3719a979b82f70464465985e8922700d2. HELLO and six STATUS replies OK; USB er/rxo/rej all zero.

The BYTE8 test DID run. An early statement that its placement prevented it from
running was incorrect and was corrected; no corresponding code change was
applied. Startup had not yet reached the frontend when those early logs were read.

The real first round completed on the GPU but matched only 5506 of 10240 bytes
(report displays two-round target 20480), stage9, pending0. GPU submissions6/6
retired. No second round ran. Another client later failed enumeration with setup4,
vk=-3. These are distinct failures. Metal publication remained blocked,
handoff offers0/done0; CPU copy6/retired6. SpringBoard and backboardd started;
watchdogd SIGTRAP remains. UEFI active/loaded/failed24/1/0. Coherent state2,
rounds4/4, view1/1 remained good. A650 typed R8 storage is **not qualified**.

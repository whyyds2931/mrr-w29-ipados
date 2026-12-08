from pathlib import Path
import json
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
meta=json.loads((task/'.scratch/mrr-live-20261205-034112/metadata.json').read_text())
evidence=f'''

## r37 real hardware result — failed qualification

Flashed preload 2026-12-05: Sending 4.547s, Writing 1.360s, both OKAY; reboot
recovery OKAY. Capture `.scratch/mrr-live-20261205-034112` is {meta['bytes']} bytes,
SHA256 {meta['sha256']}. HELLO and six STATUS replies OK; USB er/rxo/rej all zero.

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
'''
for p in [task/'roadmap/r37_metal_byte8.md',dev/'docs/28-r37-metal-byte8.md']:
    s=p.read_text().replace('Status: complete candidate built and audited; awaiting hardware qualification.',
        'Status: flashed; GPU byte task retired but readback failed. Metal was not published.')
    p.write_text(s+evidence)
p=dev/'porting.toml';s=p.read_text().replace('尚未刷入，真实字节执行和Metal合成待验证。详见 docs/28-r37-metal-byte8.md。',
    '已刷入：BYTE8首轮5506/10240匹配，stage9，GPU sub6/6退休，Metal被拦下，handoff0。不是测试未运行。详见 docs/28-r37-metal-byte8.md。');p.write_text(s)
report='''# r38 A650 byte access using aligned word operations

Status: source and signed frontend built; compiler tests and final image pending.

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
'''
(task/'roadmap/r38_metal_byte32.md').write_text(report)
(dev/'docs/29-r38-metal-byte32.md').write_text(report)
en='''

## MRR r38 byte lowering after failed r37 qualification

r37's typed R8 task retired but only5506/10240 first-round bytes matched. The
frontend correctly refused Metal. r38 lowers byte SSBO accesses with Mesa NIR
aligned32-bit loads and masked atomic AND/OR stores. R8 descriptors supply only
exact RESINFO bounds; byte data does not use typed R8 instructions. Scalar byte
bounds checks preserve partial words and array lengths; dynamic259-byte range
and out-of-range shader cases join the per-process readback gate. Native NIR
tests validate the actual lowering; A650 execution still requires hardware.
'''
zh='''

## r38 字节访问转换

r37 实机任务已退休，但首轮仅5506/10240字节匹配，Metal 被资格测试拦下。
r38 改用 Mesa NIR 的对齐32位读和掩码原子AND/OR写。R8描述符只查询精确
边界，不再用于字节数据读写；逐字节边界检查覆盖尾部不足一个字的范围。
测试新增259字节动态范围、真实数组长度和越界读写，并保留每个缓冲区的
首个错误。主机 NIR 测试与实际 GPU 执行结果分别记录，不将编译成功视为加速成功。
'''
for p,s in [(root/'drivers/AdrenoMetal/README.md',en),(root/'docs/drivers/adreno-metal.md',en),(root/'docs/zh/drivers/adreno-metal.md',zh)]:
    with p.open('a') as f:f.write(s)
print('r37 real failure and r38 implementation documented')

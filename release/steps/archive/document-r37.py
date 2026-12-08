from pathlib import Path
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
en='''

## Experimental A650 byte storage qualification (MRR r37)

The MRR board opts into `gpu-storage8-test=1`. The frontend sets
`TU_A650_STORAGE8_TEST=1` and qualifies Turnip before opening a Metal device in
each process. Darwin A650 uses R32 + R8 descriptors, retaining the original
32-bit access path without claiming A7xx `isam.v` or 16-bit storage. The
existing IR3 typed R8 scalar load/store implementation is under test; this is
not a conformance claim or a removal of the runtime capability floor.

Two compute rounds read CPU-written bytes and write unsigned/signed scalars,
four-component vectors and a dynamically offset SSBO. Descriptor-array indices
come from push constants. The CPU checks all 20,480 bytes including untouched
neighbors and input data. Marker 6304/6308 means a complete matching round;
63f1..63f9 identifies failure, and BYTE8 records counts. A failed test returns
no Metal device. A five-second GPU fence timeout retains in-flight resources
instead of freeing live BOs or blocking in vkDeviceWaitIdle. Build success alone
does not qualify this path; actual byte readback and system scanout are separate
hardware requirements.

Reference: gts7xlwifi `drivers/Adreno650/T970-GPU-FAULT-FREEZE.md`, main2
(2026-11-11), used Mesa 85fda3b and metal2vulkan 555b13d. MRR retains the newer
87a869f translator and its storageBuffer8BitAccess requirement.
'''
zh='''

## A650 字节存储实验验证（MRR r37）

板级参数 `gpu-storage8-test=1` 启用受控实验。Darwin A650 使用 R32+R8
双描述符，保留原来的 32 位访问，不伪装 A7xx 的 isam.v/16 位存储能力。
每个进程创建 Metal 设备前必须通过两轮真实 GPU 字节读写；验证数组索引、
有符号与无符号标量、四分量向量、动态偏移和未写入的邻接字节，共 20480 字节。
6304/6308 表示两轮通过，63f1..63f9 表示失败阶段。失败返回空设备；等待
GPU 超过五秒则保留未退休资源，避免释放仍使用的 BO 或无期限 WaitIdle。
该路径尚需实机资格验证，不代表 Vulkan 一致性测试通过或系统合成已完成。

参考 gts7xlwifi 的 main2 实测记录：Mesa 85fda3b、metal2vulkan 555b13d。
本机保留新版 87a869f 及其 storageBuffer8BitAccess 硬要求。
'''
for p,text in [(root/'drivers/AdrenoMetal/README.md',en),(root/'docs/drivers/adreno-metal.md',en),(root/'docs/zh/drivers/adreno-metal.md',zh)]:
    with p.open('a') as f:f.write(text)
report='''# r37 A650 byte storage candidate

Status: source implemented; build and hardware qualification pending.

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
'''
(task/'roadmap/r37_metal_byte8.md').write_text(report)
(dev/'docs/28-r37-metal-byte8.md').write_text(report)
print('r37 evidence and limitations documented')

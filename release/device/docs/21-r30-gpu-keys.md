# r30：A650 GPU、菜单统计与实体键准备

2026-12-04。r29 已确认本机 GT7382 触摸能够产生 IOHID 事件，但进入锁屏后界面明显卡顿；UniXNU 菜单的实体键没有输入，底部又把 TOML 注入数量 `0` 误显示成驱动数量。r30 先引入 MRR-W29/SM8250 的 A650 内核路径，并把菜单统计语义修正。实体键属于 boot UEFI，本轮只允许刷 `preload`，所以仅完成代码和 boot 镜像准备，不会随 r30 preload 生效。

## 来源与范围

- GPU 采用 Adreno 650、GMU/HFI、PM4、ArmSmmu4K 的公开 A650/SM8250 实现；固件由本机 Linux 固件清单生成，板级参数仍来自 MRR-W29 Linux，而不是 MatePad 11 配置。
- `pipa-gpu=3 pipa-gpu-perf=7` 只启用 mode-3 的 CX/GPU-SMMU 时钟阶段；没有声称 Metal、完整 3D 或 DVFS 已在真机验证。
- 触摸继续使用 `kits/mrr_w29/NativeHidInput.cpp` 和 GT7382。构建报告记录该源 SHA256 为 `47d05081...`，没有选择 `ShengHidInput`/`ShengNovatekTouch`。
- UniXNU 底部改为 `UEFI <active> active    injected <loaded> loaded / <failed> failed    kits <n>    acpi <n>`，避免把 TOML 注入数 `0` 解释为系统没有驱动。
- MRR UEFI 键盘 DXE 按本机 Linux DT 改为 PM8150 GPIO6=音量上、RESIN=音量下、KPDPWR=电源确认，并接受 GPIO protocol revision `0x10000`。完整 boot 产物为 `H:/matepad-linux/out/boot-uefi-v2.img`，SHA256 `9535e860959bf3cb06621d92c1d360ba1c20e80206d975c8ec23000b8e4fd23f`；未获 boot 刷写授权，不能在本轮使用。

## 全新构建

构建目录为 `/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh`。没有使用 `E:/mrr-w29-backup/xnu-cache-r30`、旧 kernel、旧 payload 或 `.scratch/r21-efi`。缺失输入通过代理重新下载：Apple XNU 10063.121.3/8796.101.5、LLVM `58c46bae...`、Libc `899a3b2d...`，DriverKit/TrustCache 26 个头按 Git blob SHA-1 校验。XNU 固定提交 `d8b80295118ef25ac3a784134bcf95cd8e88109f`。

`build-adreno650.py` 现在从生成树 `kits/mrr_w29` 反解设备仓根目录，读取真正的 A650 驱动、kit 和 `GpuFirmwareA650.c`；不再错误地从主包目录取文件。`LinkStubs.c` 增加 A650 路径需要的弱定义；数组形状来自 gts7xlwifi，MRR 未启用 outside-memory patch 时 `vm_outside_valid == NULL` 保持安全失败，BootLog 导出也保持可选。

Legacy 显示需要当前 prelink 候选，因此同一全新输出目录分两阶段构建：先关闭 GPU/legacy display 产生 bootstrap kernel `92ba761f...`，登记为本次候选后恢复完整 r30 配置重建。最终原始完整 kernel 为 125,517,824 bytes，SHA256 `32f6dca103f3f0cdd22be7e29ea5c9484e7fabe8ce8802456b59efaa64e2710b`；payload entry/panic patch 后 kernel 为 `a4a38df8b7a5bdb26df4cc446a01a60fd11135e31f04c4ebf6c228b43db55350`。

## EFI 与最终 payload

基础 payload builder 仍不为本机 SimpleInit 路线放入两个启动文件。本轮没有提取旧版：UniXNU.efi 从全新 package 构建，SHA256 `620948b0...`；DarwinBoot 固定提交 `5243c68e...`，在本次生成树独立构建，SHA256 `a3c32dea...`。两者分别回读为 AArch64 EFI application 和 EFI boot-service driver，并写入 `EFI/UniXNU/UNIXNU.EFI`、`EFI/UniXNU/DarwinBoot.efi`。

新的 TrustCache 由 IPSW 原始两个模块（2478+76 entries）生成，SHA256 `7416ca4f...`。Data seed 继续使用已验证的项目 seed `/home/whyyds/ipados-research/seeds/data-seed.dbr`，SHA256 `16975fb5...`；它不是用户提供的旧 kernel/payload 缓存。ADT 保留稳定身份 `unique-chip-id=0x77441c65b8f4767b`、`chip-id=0x207`，并含零占位的 `PackedRAMDisk` 与 `TrustCache`。

最终镜像：

- `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-r30.img`
- 218,103,808 bytes（208 MiB）
- SHA256 `330a9e92c7e74b11989bee975912bdfdde2d0e13dd609b29322351ec063ccd81`
- 参数长度 694 bytes；包含 `pipa-gpu=3`、`pipa-gpu-perf=7`、`sheng-build-tag=mrr-r30-a650-mode3`、`mrr-touch=1`、`native-ufs-root=1`、`sheng-pmgr=2`

## 验证状态

DarwinBoot 的 kernel parser、packed ramdisk、memory window、loader inputs、ADT window 和 outside-memory 主机测试全部通过；clang 14 的 ctypes 测试显式预载对应 UBSan runtime。A650 归档、完整 kernel、UniXNU package、DarwinBoot、TrustCache、payload 构建均成功。最终 FAT 逐文件回读哈希、EFI 类型、菜单 UTF-16 文本、ADT 身份和占位、DBRDISK1 8 GiB expanded size、参数及 208 MiB 容量全部通过；`porting-record.py check` 为 15 areas passed。

尚未在真机确认 A650 mode-3 是否改善卡顿，也未确认 GPU 是否引入新的卡死。只允许执行 `fastboot flash preload payload-mrr-w29-a650-r30.img`；禁止刷 userdata、boot、patch、recovery、super 和 GPT。

## 首次刷写与启动采集

2026-12-04 08:58（Asia/Shanghai），用户确认进入 fastboot 后，核验设备 UDT6R21714000933、product=kona、preload=0x57800000、最终镜像SHA256一致。仅刷 preload：Sending 4.593s、Writing 1.209s均OKAY，退出0；随后reboot OKAY。刷写记录为Windows项目`.scratch/r30-fastboot-flash.json`。

USB COM31（MRRXNUUSBDEBUG）采集120秒，保存至Windows项目`.scratch/mrr-live-20261204-085807/`，85838 bytes，原始SHA256 `8e62e01961089cc46b220827ae37ee6288053fa25283d765725afd835f82b0bd`。HELLO和三次STATUS全部OK，运行标签mrr-r30-a650-mode3；采集期间没有连接中断或观察到重启。t116进程140，SpringBoard/backboardd均存在，display copy=retired=5/status0，背光pair455/errors0。GT7382识别成功、service1，但frames2/reports0/attempts0持续未增长，尚不能确认当前触摸交互。watchdogd出现三次SIGTRAP退出，不能据此称系统完全稳定。日志未获得GPU MAP/GPB初始化行，不能认定GPU加速或流畅度改善。UEFI菜单统计与实体键仍需屏幕/用户观察；本次未刷boot。

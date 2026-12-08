# r31：GPU 启动接线与 preload 菜单按键

2026-12-04。用户反馈 r30 触摸可用但 UI 仍卡、UniXNU 音量/电源键无效。

## 实际问题与修改

`LegacyDisplayProbe.cpp` 原调用 `sheng_gpu_power_probe`，链接到空弱实现；A650 的 `native_gpu_probe` 没有调用者。r31 改在触摸初始化之后启动真实 GPU 工作线程。`GpuProbe.cpp` 保存线程创建返回值，并导出仅读取缓存的 `native_gpu_log_status`，由已有 USB 监视线程每五秒调用，不在日志线程读 MMIO。`BootProgress.c` 同时报告现有 CPU copy 的 last/mean/max 微秒及字节数。

仍使用 `pipa-gpu=3 pipa-gpu-perf=7`，硬件窗口与固件按本机 Linux 来源 `docs/gpu-a650-mrr.md`。mode 3 仅进入 CX/SMMU 时钟阶段，尚无 Metal/IOAccelerator，CPU 显示复制未替换。r31 不保证流畅度改善，也不把日志增加称为加速。

按键修正此前只在未刷的 boot 产物中。UniXNU Main.c 在菜单前调用 InjectDrivers，因此可以通过 preload 注入板级 DXE，无需改 boot。板级源位于 Windows 父项目 `edk2-src/MrrButtonsDxe.c`，新增独立 `MrrButtonsPayload.dsc`。采用本机 Linux PM8150 GPIO6（厂商 ABI 一基编号）音量上、PON RESIN selector1 音量下、KPDPWR selector0 电源确认；证据见父项目 `docs/uefi-menu-validation.md`。

`MRR_PRELOAD_UPDATE` 只匹配旧 MRR 输入句柄的 vendor GUID `7d9a1c4e-3b52-4f0d-9a61-2c8e4417a3d8` 并断开其消费者，避免双重事件。其他键盘保持连接。旧驱动无法断开则拒绝安装新输入。`ConnectController` 从 DEBUG 宏移出，避免禁用日志时根本未执行。新驱动连接自己的控制台输入句柄；配置 `connect=false`，避免全局重连又带回旧驱动。

## 构建与检查

使用本轮新建的 `UniXNU/out-r30-fresh` 增量构建，没有使用 `E:/mrr-w29-backup/xnu-cache-r30`。源 XNU 固定 `d8b80295118ef25ac3a784134bcf95cd8e88109f`。原版 Apple kernelcache 使用项目哈希校验的固定 21H461 输入，prelink 校验通过；平台内核、按键驱动是本轮重编译。

构建需要同时设置 `UNIXNU_UEFI=/home/whyyds/uefi-sheng`，供嵌套 boot-progress 构建取 Font.h；仅传 CLI `--uefi` 不会传到该脚本。PATH 前置 out-r30-fresh/tools 的 python3.11。独立按键构建脚本为 Windows项目 `.scratch/build-r31-keys.sh`。

主机测试 `scripts/test-uefi-keys.sh` 及额外 `-DMDEPKG_NDEBUG -DMRR_PRELOAD_UPDATE=1` 的 AARCH64/QEMU 测试通过：GPIO/PON映射、首个按下忽略、上升沿、失败读保持、旧句柄精确替换、断开失败中止和连接不依赖DEBUG。模拟测试不代替实机。

完整 XNU 和 prelink 中 `_native_gpu_probe`、`_native_gpu_log_status` 均为 external text 强符号；`native_legacy_display_late_probe+0x5c` 的 BL 指向 `_native_gpu_probe`。最终内核预链接 SHA256 为 `33db4c2ceca5140a82f18cd72667726746931984460c5be976b9cd3727713cd6`。

## 最终封装与验收

Windows项目 `.scratch/finalize-r31.py` 将全新 r30 启动器及新按键 EFI 放入 r31 FAT，菜单倒计时为10秒，驱动配置如下：

```toml
[[driver]]
path = "MrrButtonsDxe.efi"
connect = false
```

镜像 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-keys-r31.img`，208 MiB。相邻 `.verified.json` 记录最终整图与逐文件 SHA256。回读检查新内核标记、按键EFI的AARCH64/boot-service-driver类型、菜单配置、身份/ADT占位、TrustCache、8 GiB expanded Data seed；保留r30镜像。

最终回读通过，整图 SHA256 `1d6e59b67fe984916237ca5c1067552494704eaf3b18be9d7b29bf87696a867a`，按键EFI `f2aedfd2a6782e1b3040bf19ef6d2b2910663e0994775a95b9bc086055ae86aa`。`porting-record.py check` 的15个area通过。尚未刷入；fastboot devices为空，已请用户手动进入fastboot。

2026-12-04 09:21（Asia/Shanghai），用户已进入fastboot；核验序列号UDT6R21714000933、kona、preload容量0x57800000和镜像哈希后，仅刷preload成功：Sending 4.591s、Writing 1.063s，均OKAY；reboot OKAY。记录 `.scratch/r31-fastboot-flash.json`，启动采集 `.scratch/mrr-live-20261204-092057/`。尚待菜单按键反馈和USB运行结果。

仅允许刷 preload。实机待验证：菜单显示 injected 1 loaded / 0 failed；音量键选择、电源键确认；USB `MRR GPU` 的线程状态/MAP/GPB；`MRR PERF`与触摸计数；持续观察黑屏/重启/watchdogd，不能以编译成功代替实机稳定。

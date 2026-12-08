# r19：双 RT8555 背光与苹果标志停滞

## 实机现象与边界

r18 已刷入 preload。用户报告黑底苹果标志停留数分钟，左右半屏亮度不同。
静态画面不能证明 CPU 死锁，亮度不同也不能直接证明一条 DSI 链路未驱动。
r19 修复已找到的背光源码错误，同时提供不中断启动的现场状态；已刷入，尚未实机验收。

## 硬件证据

- 本机厂商源码 `mrr-vendor-kernel-src/arch/arm64/boot/dts/vendor/qcom/kona-qupv3.dtsi:170`：
  `i2c@988000` 是 wrapper0 SE2，时钟 `GCC_QUPV3_WRAP0_S2_CLK`。
- 同源码 `drivers/clk/qcom/gcc-kona.c` 的 `gcc_qupv3_wrap0_s2_clk`：
  vote `0x52008` bit12，halt `0x1726c`。旧 MRR 驱动误用了 SE3 的 bit13/`0x1739c`。
  本机 mainline 与 matepad-linux-kernel 的 `gcc-sm8250.c` 也一致。
- `H:/matepad-linux/drivers/mrr-rt8555/mrr_rt8555.c` 与
  `H:/matepad-linux/docs/rt8555-dual-sync6-result.md`：两路 `0xa8c000`、`0x988000`，
  同地址 `0x31`，使能 GPIO10/154；亮度为 reg04 低8位、reg05 低2位，范围0..910。
  使用一个连续事务 `{0x04, low, high}` 并读回，保留 reg05 高6位。
  硅片闪烁码按厂商处理向下减1；每次调光前恢复 reg08=0x70。

## 修改

`MrrRt8555State.h` 是实际驱动使用的无阻塞状态机：11步初始化、双字节初值读取、
等待两路都就绪、恢复调光模式、连续亮度写、双字节读回确认。
旧驱动将失败写记成成功、第一路就绪即发布服务、第二路先就绪可能写零，均已修正。
失败保留未完成状态，100..1000ms有界退避；计时器覆盖空闲但待重试的情况。
pair=-1 表示当前目标尚未经两路确认，不能作为成功。

这不是跨两颗芯片的硬件原子事务：一颗持续故障时不能保证物理亮度一致。
不会用假的成功值隐藏错误；持续异步重试，现场显示错误计数。

启用 `CONFIG_XNU_BOOT_PROGRESS=y`、`boot-progress=2`、`boot-diag-resume=15`。
MRR 的实现接受模式1/2；不能照抄 Tab S7+ 的模式3。
诊断页对有效系统帧让出显示，15秒无新帧时恢复，显示进程、退出原因、UFS、内存、
帧计数和双背光状态。真实 `BootProcessProbe.c` 编入归档；可选用户态栈遍历未启用，
trace ready=0，不能把占位函数当作已采集栈。
构建器改为 MRR 包路径，去掉 MatePad 11 专用 ADSP 文件读取器依赖。
MRR 原来没有选入核心 `zzz-boot-progress.patch`。设备末尾的 `series-progress`
现在应用同一补丁的副本，仅调整 `PE_init_kprintf` 上下文，使 USB 初始化先执行，
保留其日志 tee；启动、帧缓冲绑定、IRQ采样、exec、进程退出均有真实调用点。
构建前重新运行 `unixnu defconfig mrr_w29_defconfig`，防止输出目录旧 `.config`
覆盖源配置；Linux 构建同时显式设置 `UNIXNU_UEFI=/home/whyyds/uefi-sheng`。
没有设置复位探针，也没有通过禁用系统服务来猜测绕过卡点。

## 主机验证与实机判读

`tests/rt8555-state.cpp` 直接测试生产状态机，覆盖两种启动顺序、初始化/写/读失败、
读回不符、连续事务、寄存器高位保留、退避、零亮度、目标变化。
用 g++ C++17、`-Wall -Wextra -Werror -fsanitize=address,undefined` 运行通过。

真机应检查两路亮度是否一致、BL pair 是否为非负数、errors 是否持续增长；
卡在苹果时拍摄恢复的诊断页，按 uptime/PROC passes/退出记录/SWAP 判断下一处阻塞。
32MiB Data 空间可能限制完整用户态，但目前没有 ENOSPC 现场证据，不能宣布为根因，
也不盲用要求持久写入后端的8GiB seed。

刷写仍仅限 preload；保留 EFI/UniXNU 路径，保护 userdata 等其余分区。

## 构建与刷入结果

内核构建/预链接通过；去掉诊断页遗留的 dby_touch_probe_entry/dby_torch_start 调用，
不链接 MatePad 11 硬件驱动。模式2不冻结的生产核心测试也通过。

208MiB 镜像 `payload-mrr-w29-backlight-status-r19.img`，
SHA256 `4b78c3ebbe678b8d07d2f9d87786c6d3dbd8804101ab563ffd43f83f3cd4b58a`。
预链接内核 `6722ac62f1fc5b4f16f0f27573742d1bf89a12998457d873d3923e40a5be333d`；
payload 内核 `e07ccb1cabb92a5aa1d5c416211262fe687005fca465d19d15ff3697b0d34397`。
FAT 回读验证真实采样函数为强符号；EFI/TrustCache/Data seed 与r18相同，
ADT仅256字节随机种子改变，启动参数602字节。镜像旁 `.verified.json` 保存完整清单。

设备 `UDT6R21714000933` 返回 kona、preload=0x57800000，核对 Windows 镜像哈希后刷入：
Sending OKAY 4.564s、Writing OKAY 1.019s、退出码0，随后 reboot OKAY。
fastboot 自动只读 fetch super 不支持，不是写super失败。
左右亮度/锁屏/诊断画面等实机结果待用户反馈。

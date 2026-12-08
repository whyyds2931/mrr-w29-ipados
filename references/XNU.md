# Apple XNU 研究报告

- 仓库：`https://github.com/apple-oss-distributions/xnu`
- 分支 / commit：`main` / `f6217f891ac0bb64bf3d375211650a4c1ff8ca1ea`
- 提交日期：2025-10-04（公开源码 HEAD）
- 研究日期：2026-11-28
- 注意：UniXNU 的 iPadOS 17.7.11 profile 钉的是 **`xnu-10063.141.1`**（`docs/xnu/source-and-patches.md` 第 3–7 行），不是 HEAD。做移植必须以 profile 钉的版本为准。
- 已核验存在的路径（GitHub Contents API 200）：`osfmk/arm64/start.s`、`osfmk/arm64/arm64_init.c`、`pexpert/pexpert/arm64/PE_arm_init.c`、`bsd/init/main.c`、`iokit/IOKit/IOKitLib.h`。

## 1. XNU 是什么

XNU = **Mach + BSD + IOKit** 的混合内核：

- **Mach**：任务/线程、虚拟内存、IPC、调度、异常；
- **BSD**：进程模型、文件系统、网络栈、权限、POSIX 系统调用；
- **IOKit**：驱动框架、设备树匹配、电源管理、用户态驱动代理（DriverKit）。

它不是一个“像 Linux 一样什么驱动都自带”的内核。XNU 的硬件支持来自平台 kext（Apple 的 `AppleARMPE`、`AppleA7IOP`、`AppleS5L` 等）和设备树；第三方板卡要自己写 kext 或 patch 平台层。

## 2. ARM64 启动路径

```text
iBoot/LLB（Apple） 或 UniXNU 的 DarwinBoot（非 Apple）
  └─ XNU: osfmk/arm64/start.s
       ├─ 设置异常向量、页表、CPU 启动
       ├─ arm64_init.c: 初始化平台、内存、中断控制器
       └─ pexpert/pexpert/arm64/PE_arm_init.c: 解析 DeviceTree / boot args
            └─ bsd_init (bsd/init/main.c): 建立 BSD 子系统、根卷、launchd
                 └─ IOKit: 匹配 kext，发布设备服务
```

关键事实：

- **4 KiB 页**。UniXNU 的 XNU 构建用 `MACHINE_CONFIGS=BCM2837` 来拿 4 KiB 页布局（`docs/xnu/source-and-patches.md` 第 95–103 行），这和 Apple 设备常见的 16 KiB 页不同；预链接地址 `ARM64_LINK_ADDR=0xfffffff007004000`、`ARM64_PLKSEG_ADDR=0xfffffff004004000`。
- **预链接内核**（prelinked kernel）不是普通 `vmlinux`。它把内核和一批 kext 在构建时链接成一个 Mach-O，启动时由 `DarwinBoot` 校验、装入、跳转；这要求目标 iPadOS 的原始 `kernelcache` ABI 对齐。
- **DeviceTree 是 Apple Device Tree（ADT）**，不是 Linux FDT 的简单复制。ADT 的节点名、属性（`device_type`、`AAPL,phandle`、`reg`、`interrupt-parent`）由 UEFI 的 `ArmDTPlatform` 生成。
- **IOKit 匹配**依赖 `IOPlatformDevice` + `IOClass` 字符串；驱动可以用 `#if defined(XNU_MY_OPTION)` 在 `Info.plist` 里加匹配项（UniXNU patch 模板，见 `docs/xnu/source-and-patches.md` 第 76–86 行）。

## 3. 与 Linux 内核的关键差异（对移植有直接后果）

| 维度 | Linux | XNU |
| --- | --- | --- |
| 驱动模型 | `platform_driver` / `device_tree` / `probe()` | IOKit `IOService` + `IOPlatformDevice` 匹配；kext 是 Mach-O |
| 设备树 | FDT（DTB），可直接改 DTS | ADT，需 UEFI 阶段生成/注入；节点属性不同 |
| 内存管理 | 4K/16K/64K 页可配，`mem_map` | 固定 4K 页（本项目），`pmap`/`vm_page` |
| 中断 | GIC + irqchip 框架 | `AppleARMPE`/`ArmCpu` 的 IPI/IRQ 路由；GIC 需按 XNU 方式描述 |
| 存储 | block layer + filesystem | `IOStorageFamily` + APFS 用户空间/内核组件 |
| 音频 | ASoC + ALSA | 无 ASoC；要自己写 IOKit 音频驱动 + ADSP/APR |
| GPU | DRM/Freedreno | 原生 Metal kext 或 `AdrenoMetal` 桥 |
| 用户空间 | glibc/systemd | launchd/SpringBoard/iPadOS 服务 |

**结论：Linux 驱动不能直接编译成 XNU 驱动；“寄存器序列 + 硬件知识”可复用，“代码”不可复用。**

## 4. 公开 XNU 的边界

公开仓库只给你内核源码。它**不包含**：

- iPadOS 的 System/Data 卷内容、SpringBoard、锁屏、系统服务；
- Apple 的闭源 kext（显示、GPU、音频、Wi-Fi、电源等）；
- iPadOS 的 `kernelcache`、TrustCache、AMFI 策略、代码签名材料；
- Apple 的 iBoot/LLB、硬件初始化固件。

所以“编译出 XNU”只是第一步；真正让 iPadOS 跑起来，需要合法 IPSW 里的用户空间和预链接 ABI，以及 UniXNU 的 patch/kext。

## 5. 对 MRR-W29 的具体要求

1. **XNU 版本必须与目标 iPadOS 一致。** 不能拿 HEAD 编一个内核去配 17.7.11 的 kernelcache；ABI/结构体偏移会错。
2. **4 KiB 页布局**要沿用 UniXNU 的 `BCM2837` 配置；不要改成 16 KiB。
3. **ADT 要按 MRR 的 GIC、UART、UFS、PMIC、面板、触摸重新生成**；Linux DTS 只能作为地址/中断号的来源。
4. **平台 kext 至少要有**：CPU/簇、GIC、UART（调试）、UFS、显示 scanout、HID 输入、电源/充电。GPU/音频/Wi-Fi 是后置。
5. **没有 Apple 的 `AppleARMPE` 等闭源 kext**，UniXNU 用 `ArmDTPlatform` + 自研 kext 替代；MRR 要沿用这套替代，而不是幻想“把 Apple 驱动搬过来”。

## 6. 结论

XNU 是“可启动的内核”，不是“可运行的系统”。MRR 的 XNU 工作应聚焦在：**用 UniXNU 的 17.7.11 profile 编出预链接内核，生成 MRR 的 ADT，让 `DarwinBoot` 跳进去并看到 UART 日志**。在这之前，讨论 GPU/音频/网络都没有意义。

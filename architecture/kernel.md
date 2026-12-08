# XNU 内核在 MRR-W29 上的适配要点

- 研究日期：2026-11-28
- 证据：XNU `osfmk/arm64/start.s`、`arm64_init.c`、`pexpert/pexpert/arm64/PE_arm_init.c`、`bsd/init/main.c`；UniXNU `docs/xnu/source-and-patches.md`、`docs/xnu/four-k-page-tables.md`（如存在）。

## 1. 版本与构建参数

| 项 | 值 | 来源 |
| --- | --- | --- |
| XNU 版本 | `xnu-10063.141.1` | UniXNU iPadOS 17.7.11 profile |
| Darwin | 23.6.0 | 同上 |
| 架构 | ARM64 | 同上 |
| 页大小 | **4 KiB** | UniXNU 用 `MACHINE_CONFIGS=BCM2837` 拿 4K 页布局 |
| 链接地址 | `0xfffffff007004000` | `ARM64_LINK_ADDR` |
| PLK 段地址 | `0xfffffff004004000` | `ARM64_PLKSEG_ADDR` |
| 部署目标 | `-miphoneos-version-min=17.0 -DXNU_TARGET_OS_IOS` | 构建 flags |
| LTO | 0 | 保持对象/链接可读 |
| 边界检查 | 0 | `BOUND_CHECKS=0` |

## 2. ARM64 启动的关键顺序

```text
start.s
  ├─ 设置 VBAR/异常向量
  ├─ 建立早期页表（4K）
  ├─ 启用 MMU/caches
  └─ 跳 arm64_init
       ├─ 识别 CPU/簇
       ├─ 初始化平台（PE）
       ├─ 初始化 GIC/定时器
       └─ 跳 bsd_init
            ├─ 建立 BSD 进程 0
            ├─ 挂根卷
            └─ 启动 launchd
```

对 MRR 的硬要求：

1. **CPU 启动**：MRR 是 4+3+1 簇；XNU 需要正确的 `cluster_type`/CPU ID 映射，否则调度器/跨簇迁移会异常（dby 的 `native-smp-type-clusters` 就是为此）。
2. **GIC**：中断号、SPI/PPI 分组、IPI 基址必须与 MRR 的 GIC 配置一致；gts 还针对 T970 安全固件把 SPI IPI 移到 group1。
3. **定时器**：ARM generic timer 的频率/中断要正确，否则 `mach_absolute_time` 漂移。
4. **UART**：早期日志是 bring-up 的生命线；MRR 可以用 UART 或 `QcomXnuUsbDebug` CDC-ACM。
5. **内存图**：DRAM 基址/大小、GPU/ADSP/TA carveout、runtime 保留区；错一个就会 panic 或花屏。

## 3. 平台专家（PE）与 ADT

- XNU 通过 `PE_arm_init.c` 解析 Apple Device Tree / boot args，建立 `PE` 状态。
- ADT 至少要有：`/chosen`、`/cpus`、`/memory`、`/arm-io`（UART、GIC）、`/pci`、`/ufs`、`/display`、`/touch`、`/pmic`。
- Linux DTS 的 `reg`/`interrupts`/`clocks` 可以作为来源，但 ADT 的节点名/属性必须按 Apple 的绑定写。
- MRR 的 ADT 需要新写；不能把 `sm8250-huawei-mrr-w29.dts` 直接 `dtc` 成 DTB 丢给 XNU。

## 4. IOKit 与 kext

- XNU 的驱动是 Mach-O kext，匹配 `IOPlatformDevice`；不是 Linux `platform_driver`。
- 驱动可以 patch `Info.plist` 加匹配项（UniXNU 的 `#if defined(XNU_MY_OPTION)` 模式）。
- kext 需要预链接/TrustCache；不能“编译完直接 insmod”。
- MRR 的最小 kext 集：存储（ShengUfs）、显示（GopFramebuffer/NativeLegacyDisplay）、输入（ShengHidInput + GT7382 核心）、平台（ArmDTPlatform/ArmCpu）。GPU/音频/网络/电源后置。

## 5. 与 Linux 内核的差异（移植时最容易犯的错）

| 错法 | 后果 |
| --- | --- |
| 把 Linux `platform_driver` 直接改写成 kext | probe 时机/资源管理/中断模型全不对 |
| 把 Linux DTB 当 ADT 用 | XNU 找不到设备/panic |
| 沿用 Linux 的 16K/64K 页假设 | XNU 4K 页表/内存分配崩 |
| 用 Linux 的 `ioremap`/`readl` 直接写 | XNU 需要 `IOMemoryMap`/`MemoryDescriptor` |
| 认为“同 SoC 就能复用所有驱动” | 板级 PMIC/面板/触摸/音频全不同 |

## 6. 最小可启动内核目标

| 目标 | 判据 |
| --- | --- |
| K0 | `start.s` 跑到 `arm64_init`，UART 有第一条日志 |
| K1 | `PE_arm_init` 解析 ADT 成功，打印内存/CPU |
| K2 | `bsd_init` 建立进程 0，不 panic |
| K3 | IOKit 匹配到平台设备（至少 UART/GIC） |
| K4 | 尝试挂根卷（可以失败，但要有明确错误） |

## 7. 结论

MRR 的 XNU 适配不是“改几个宏”，而是三件事：**4K 页 + 正确 ADT + 正确内存图**。这三件做对，XNU 能跑到 `bsd_init`；做错，连第一条日志都看不到。GPU/音频/网络都是在这之后的事。

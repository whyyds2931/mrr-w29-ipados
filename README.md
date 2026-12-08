# MRR-W29 iPadOS 移植研究

> 研究对象：Huawei MatePad Pro 10.8（2021），MRR-W29 VA，Snapdragon 870 / SM8250-AC，Adreno 650。
> 最新状态（2026-12-04）：**r29 于01:41仅刷preload成功；实机首次读取即识别GT7382，已收到467次成功HID触摸上报，errors/timeouts/bad均0。** 本机3.008V/1.8V供电和GPIO38复位补齐后，SDA/SCL恢复高电平；r27的时钟初始化与r28的FIFO初始化保留。系统在t116出现显示提交、双背光455；已请求用户验证点按和上滑，UI交互尚待确认。主机测试、完整构建及镜像回读通过。保留r24 Data与双背光。见 [r29触摸记录](roadmap/r29_touch_power.md)、[r27触摸记录](roadmap/r27_touch_clock.md)。
> 下文保留 2026-11-28 的初期研究结论，历史阶段限制/未开始项不代表当前状态。当前仅允许刷 preload，EFI 路径固定为 `EFI/UniXNU`。原始资料见 [`sources/SOURCES.md`](sources/SOURCES.md)。

## 0. 一句话结论

**这条路不是“从零把 iOS 搬到骁龙”：UniXNU 已经让 SM8250 平板启动真正的 iPadOS 用户空间，华为 MatePad 11（dby_w09）已经做到锁屏 + 触摸；三星 Tab S7+（gts7xlwifi）已经把 Adreno 650、音频、Wi-Fi/蓝牙、电池做成日常可用。MRR-W29 的真正难点不在 SoC，而在四个板级缺口：Goodix GT7382 触摸没有现成 XNU 驱动、AW88262 四扬声器没有现成 XNU 音频链路、iPadOS 根卷没有独立分区、以及休眠/唤醒从未在 Linux 上真正验证。**

所以：**“能启动 XNU / 能亮锁屏”有现实先例，概率中等；“达到可日常交互的 iPadOS”是长周期工程，概率低到中低，且第一步先要解决分区，而不是驱动。**

## 1. 先纠正三个容易误判的前提

1. **UniXNU 不是模拟器，也不是 iOS 主题。** 它把真正的 XNU 内核（iPadOS 17.7.11 对应 `xnu-10063.141.1`）预链接、装进 payload，通过 UEFI 的 `DarwinBoot` 加载，再挂载 iPadOS 的 System/Data 卷，最后由 `launchd` 启动用户空间。`docs/concepts/boot-chain.md` 与 `docs/xnu/source-and-patches.md` 是这条链的权威说明。
2. **公开的 Apple XNU 源码 ≠ 完整 iPadOS。** XNU 只提供内核（Mach + BSD + IOKit + 驱动框架）；iPadOS 的用户空间、系统服务、锁屏、SpringBoard、驱动 kext 和固件都不在公开源码里。能编译 XNU 只等于“有内核”，不等于“有系统”。
3. **同 SoC 不等于同板。** elish、dby_w09、gts7xlwifi、MRR-W29 都是 SM8250 家族，但触摸、音频功放、面板、Wi-Fi 模组、PMIC、分区布局各不相同。Linux 驱动、Linux DTB、Linux 的寄存器调试结果可以“提供知识”，不能直接“提供代码”。

## 2. 四台参考设备的定位

| 设备 | 对 MRR 的价值 | 真实状态（仓库原文） |
| --- | --- | --- |
| 小米平板 5 Pro（elish，SM8250-AC） | SoC 最接近，CPU/GPU/内存控制器常量可直接参考 | **只有移植脚手架，没有可刷 UEFI**。README 明说需要先做 `elishPkg` 才能产出可刷镜像；当前只能跑测试壳 |
| 华为 MatePad 11（dby_w09，SM8250） | **华为启动链 + 真 iPadOS 17.7.11 的最近先例** | 已进锁屏、触摸可用；GPU 未移植（CPU 渲染）、音频/网络/摄像头未开始 |
| 三星 Tab S7+（gts7xlwifi，SM8250） | **同一颗 Adreno 650 的完整功能参考** | GPU、音频、Wi-Fi/蓝牙、电池、摄像头、S Pen 均已有实现；是“做全”的样板 |
| MRR-W29（SM8250-AC） | 本项目目标 | Linux 侧显示/触摸/GPU/音频/Wi-Fi/蓝牙已有实测；UEFI 已能启动 Linux；无 iPadOS 相关任何东西 |

结论：**elish 用来抄 SoC 常量，dby_w09 用来抄华为启动链和“最小可亮屏”路径，gts7xlwifi 用来抄 Adreno 650 / QCA6390 / 音频框架。三者不能混为一谈。**

## 3. MRR-W29 已有的真实资产

这些是本项目比“从零开始”占优的地方，均有本地文档或代码证据：

- **UEFI 已经能跑（但当前不是在役启动链）。** `SM8250_UEFI.fd`（7,340,032 B）+ BootShim 曾装进 `boot` 分区，SimpleInit 菜单能从 ESP 启动 Linux；帧缓冲 1600×2560、stride 6400、GOP 可用。**当前日常启动走的是 `recovery` 里的 U-Boot+FIT**，UEFI 是已验证的备选/可复活路径（见 `docs/uefi-line-standalone.md`、`docs/INDEX.md`）。若阶段 2 走 UEFI，只刷 `boot`/`patch`，必须保留 `recovery` 回退。
- **SoC 侧完整。** SM8250-AC、Adreno 650、UFS、PM8150/PM8150B/PM8150L、QCA6390（PCIe `17cb:1101`）都在设备树中有节点；GPU 已在 Linux 下 670 MHz 稳定跑 KDE。
- **显示链路已打通。** AUO OTM1901A，双 DSI 各 4 lane，1600×2560，RGB888；背光 RT8555×2 @ I2C 0x31。Linux 原生 DRM 驱动已工作。
- **触摸已打通。** Goodix GT7382，I2C13 @ 0x5d，IRQ GPIO39（virq 257），10 点，120 Hz；Linux 驱动与帧格式在 `.scratch/touch-rate/driver/`。
- **音频已打通。** 四颗 AW88262（I2C 0x30–0x33）+ Q6 ADSP，Primary TDM、4 slot、32-bit、6.144 MHz；扬声器与麦克风均已实测。
- **无线已打通。** QCA6390 Wi-Fi（ath11k）+ 蓝牙（BlueZ A2DP 已实测）。
- **存储事实清楚。** `patch` 256 MiB 里只有前 **64 MiB 是 FAT32 ESP**（`MRR_ESP`，实占 29.8 MiB、空闲 **33.2 MiB**），+64 MiB 是原厂 `STOCKBOOT` 垫片、+192/+208 MiB 是诊断快照；`preload` **1400 MiB**（4K 块 0x243E00–0x29B5FF）确实存在；`userdata`（512 B LBA 26062848，219,480,064 扇区）为 F2FS，Arch 根是其中 16 GiB ext4 镜像文件；`boot` 96 MiB 无 vbmeta、`recovery` 96 MiB 有 `recovery_vbmeta`。全部来自 `out/gpt4.txt` 与 `patch.img.gz` 的离线解析（见 [`hardware/storage.md`](hardware/storage.md) §1.1）。

## 4. 真正的四个板级缺口

| 缺口 | 现状 | 为什么难 | 可复用 |
| --- | --- | --- | --- |
| 触摸 GT7382 | UniXNU 组件里没有 Goodix/GTX8 驱动，只有 `ShengHidInput` 通用 HID 发布器和 Novatek/STM 板级核心 | 需要新写 I2C HID 驱动：上电时序、固件/校准、10 点帧解析、坐标旋转 | Linux 寄存器序列与帧格式可复用为“知识”，代码不能直接搬 |
| 音频 AW88262 | gts 的 `T970Audio` 是 CS35L41 + ADSP/APR；MRR 是 AW88262 + Primary TDM | XNU 没有 ASoC，需要自己写 ADSP/APR/AFE 与功放 I2C 控制；四颗功放的 slot 映射已踩过坑 | MRR Linux 的 TDM/slot/功放寄存器表可直接指导 XNU 驱动 |
| iPadOS 根卷 | **容量问题比原估计更紧**：`patch` 里只有 64 MiB FAT、空闲 33.2 MiB，装不下 120 MiB 量级的内核；2026-11-29 审计后 payload 定案放 `preload`（1400 MiB，写 208 MiB，余 1.2 GiB），`patch` 的 ESP 保持不动；`userdata` 被 Arch 的 16 GiB 根镜像占着 | 没有独立块设备就没有可写的 Data 卷；UniXNU 的 `dual_sys` 方案要求 F2FS userdata + TWRP，MRR 的 userdata 是 F2FS 但根在 loop 文件里 | 只能借鉴 `dual-system-partition.md` 的“从 userdata 尾部切分区”思路，不能照脚本执行 |
| 休眠/唤醒/充电 | Linux 目前只有 s2idle，deep sleep 未验证，镜像还特意 mask 了 suspend；充电是 PM8150B | XNU 电源管理要自己写 PMIC/charger/fuel gauge + 唤醒源；没有 Linux 成功先例可抄 | gts 的 MAX77705 电池驱动只能参考框架，MRR 是 PM8150B |

## 5. 推荐路线（先不做的事）

**第一阶段不要碰 userdata，不要刷任何东西。** 先用现有 UEFI 从 ESP 启动 `UniXNU.efi`，把 XNU 跑到“能打印日志/能进 panic 画面”，证明 `DarwinBoot → XNU` 在 MRR 上成立。注意现有 ESP 只剩 33.2 MiB：**两个 EFI + 配置放得下，内核放不下**；内核 payload 在阶段 2 落到 `preload`（1400 MiB，已审计并定案，见 [`roadmap/phase_2_payload_preload.md`](roadmap/phase_2_payload_preload.md)），不动 Arch。

只有第一阶段成立后，才讨论“切 32 GB userdata 给 iPadOS 根卷”。这一步是全项目风险最高的操作，必须先做整盘备份，并在 U-Boot/initramfs 里离线执行 F2FS 缩容，不能在线做。

完整分阶段见 [`roadmap/phase_1_research.md`](roadmap/phase_1_research.md) 到 [`roadmap/phase_4_daily_use.md`](roadmap/phase_4_daily_use.md)。

## 6. 文档地图

| 目录 | 内容 |
| --- | --- |
| `references/` | 9 个参考仓库逐项分析：UniXNU、elish、dby_w09、gts7xlwifi、XNU、OpenCore、EDK2、AsahiLinux、Mesa |
| `hardware/` | 四机对照、显示、触摸、GPU、音频、存储、无线、电源 |
| `architecture/` | 启动链、内核、驱动架构、移植策略 |
| `feasibility/` | 可行性评估、驱动矩阵、风险清单 |
| `roadmap/` | 四阶段路线图与每阶段验收标准；**当前进度与 Go/No-Go 现状见 [`roadmap/phase_1_progress.md`](roadmap/phase_1_progress.md)** |
| `sources/` | 仓库 commit、实际 URL、取证限制 |

## 7. 安全红线（本阶段继续有效）

- 不刷 `boot`/`recovery`/`super`/`vbmeta`/`metadata`/`userdata`。
- 不改 GPT、不改启动链、不改现有内核/DTB/UEFI。
- 不把 elish/dby_w09/gts7xlwifi 的镜像直接刷进 MRR。
- 不下载、不分发未授权的 iPadOS 固件；后续系统文件必须来自合法授权的 IPSW。
- 所有克隆、编译、实验放在 `H:\matepad-linux\port\MRR-W29-iPadOS\` 或 WSL `~/ipados-research/`，不污染 `H:\matepad-linux` 主工程。

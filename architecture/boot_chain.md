# UniXNU 启动链与 MRR-W29 落地分析

- 研究日期：2026-11-28
- 证据：UniXNU `docs/concepts/boot-chain.md`、`docs/porting/uefi-firmware.md`、`docs/porting/steps.md`、`package/UniXNUPkg/` 源码目录、`drivers/DarwinBoot` 子模块（commit `5243c68e`）、dby_w09 / gts7xlwifi README。未做编译验证。

## 1. 完整链路

```text
┌──────────────────────────────────────────────────────────────┐
│ 1. 厂商 bootloader（华为 ABL / 三星 SBL）                     │
│    - 读 boot 分区 Android boot header                         │
│    - 不校验 kernel 内容（boot 无 vbmeta 时）                   │
└───────────────────────────┬──────────────────────────────────┘
                            │ BootShim（位置无关，塞在 kernel 槽）
┌───────────────────────────▼──────────────────────────────────┐
│ 2. UEFI 固件（BootShim 解压 FD 到内存并跳转）                  │
│    - PrePi → DXE → BDS                                       │
│    - UniXNUDxe 注册启动项 / 加载 UniXNU.efi                   │
│    - GOP / FAT / BlockIo / SimpleFileSystem 可用              │
└───────────────────────────┬──────────────────────────────────┘
                            │ UniXNU.efi
┌───────────────────────────▼──────────────────────────────────┐
│ 3. UniXNU 运行时                                              │
│    - 读 unixnu.toml / board.toml                              │
│    - 选 payload（FAT 容器：预链接内核 + kext + 固件 + TC）     │
│    - 生成/注入 ADT（Apple Device Tree）                       │
│    - 调 DarwinBoot 的 Loader 协议                             │
└───────────────────────────┬──────────────────────────────────┘
                            │ DarwinBoot
┌───────────────────────────▼──────────────────────────────────┐
│ 4. XNU 内核入口                                               │
│    osfmk/arm64/start.s → arm64_init.c → PE_arm_init.c         │
│    - 4 KiB 页表、异常向量、CPU 启动、GIC、UART                 │
│    - 解析 ADT / boot args                                     │
└───────────────────────────┬──────────────────────────────────┘
                            │ bsd_init
┌───────────────────────────▼──────────────────────────────────┐
│ 5. BSD 初始化 + IOKit 匹配                                    │
│    bsd/init/main.c → 根卷、launchd、IOKit registry             │
│    - 平台 kext（ArmDTPlatform / 板级 kext）匹配 IOPlatformDevice│
│    - 存储/显示/输入/网络/电源服务发布                          │
└───────────────────────────┬──────────────────────────────────┘
                            │ launchd
┌───────────────────────────▼──────────────────────────────────┐
│ 6. iPadOS 用户空间                                            │
│    launchd → SpringBoard → backboardd → 锁屏/桌面              │
│    - 系统卷只读，Data 卷可写                                   │
│    - 触摸/GPU/音频/网络由 IOKit 服务支撑                       │
└──────────────────────────────────────────────────────────────┘
```

## 2. 逐阶段：源码、配置、依赖、MRR 改点、障碍

### 阶段 1：厂商 bootloader → BootShim

| 项 | 内容 |
| --- | --- |
| 源码 | Mu-Silicium `BootShim/BootShim.S`（汇编，位置无关；UniXNU 文档引用，未在本仓库内） |
| 配置 | Android boot header；kernel 槽 = gzip(BootShim + UEFI FD)；`pack_uefi.py` 限制 kernel ≤ 6,110,000 B |
| 依赖 | ABL 接受 Android boot v2；`boot` 分区无 vbmeta；UEFI FD 的加载基址/大小正确 |
| MRR 改点 | 复用现有 `boot-uefi-v2.img` 打包方式；若加入 UniXNU 模块导致 FD 变大，需要裁剪或改走 ESP 加载 |
| 障碍 | **体积**：MRR FD 7,340,032 B，gzip 后约 6.0 MB，已接近 6.11 MB 上限；再加 UniXNU 可能超限 |

### 阶段 2：UEFI（PrePi/DXE/BDS）

| 项 | 内容 |
| --- | --- |
| 源码 | `package/UniXNUPkg/Driver/UniXNUDxe/UniXNUDxe.c`、`Application/UniXNU/UniXNU.c`、`Library/UniXNULib/Boot.c`；MRR 侧 `edk2-src/mrr-w29.dsc`、`mrr-w29.fdf.inc` |
| 配置 | `unixnu.toml`（payload 路径/启动项）、`board.toml`（板级参数）、FDF 里的驱动清单 |
| 依赖 | `SimpleFileSystem`、`BlockIo`、`GraphicsOutput`、`EFI_DTB_TABLE`、`LoadImage/StartImage` |
| MRR 改点 | 把 `UniXNUPkg`/`DarwinBoot`/`ArmDTPlatform`/`GopFramebuffer` 加入 DSC/FDF；或让 SimpleInit 从 ESP 加载 `UniXNU.efi`；保留 `PlatformMemoryMapLib`、`AutoReturnDxe`、`MrrButtonsDxe` |
| 障碍 | SimpleInit 能否加载 DXE 驱动/EFI App；FD 体积；`EFI_DTB_TABLE` 未被现有固件使用；`AutoReturnDxe` 不能留空壳 |

### 阶段 3：UniXNU 运行时 / payload / ADT

| 项 | 内容 |
| --- | --- |
| 源码 | `Library/UniXNULib/Config.c`（toml）、`Boot.c`（payload/loader）、`Inject.c`（ADT/kext 注入）；`drivers/ArmDTPlatform`（子模块） |
| 配置 | payload FAT（`kernel.macho`、`kexts/`、`firmware/`、`TrustCache`）；ADT DTS；`board.toml` 的 `chip_id`/`board_id`/`ramdisk`/`preload` |
| 依赖 | 预链接内核必须与 iPadOS `kernelcache` ABI 对齐；ADT 的 CPU/GIC/UART/UFS/PMIC/panel/touch 节点 |
| MRR 改点 | 新建 `mrr-w29` 设备仓库：`board.toml`、`dts/`、`patches/`；payload 放 `preload` 1400 MiB（208 MiB 卷）；ADT 用 MRR 的地址/中断/时钟 |
| 障碍 | 没有 MRR 的 ADT 生成脚本；`chip_id`/`board_id` 未知；payload 大小/分区号要实测 |

### 阶段 4：DarwinBoot → XNU 入口

| 项 | 内容 |
| --- | --- |
| 源码 | `UniXNU/DarwinBoot`（commit `5243c68e`）：Mach-O 校验、boot args、`arm64` 跳转；XNU `osfmk/arm64/start.s`、`arm64_init.c`、`pexpert/pexpert/arm64/PE_arm_init.c` |
| 配置 | `ARM64_LINK_ADDR=0xfffffff007004000`、`ARM64_PLKSEG_ADDR=0xfffffff004004000`、4 KiB 页（`BCM2837`） |
| 依赖 | 预链接内核、ADT、内存图、UART 调试通道 |
| MRR 改点 | 生成 MRR 的 ADT；把 UART/USB CDC 日志接进 DarwinBoot；确认 DRAM 保留区/GPU/ADSP carveout |
| 障碍 | XNU 入口早期没有 shell；ADT 错一个 `reg` 就 panic；内存图错会随机崩 |

### 阶段 5：BSD 初始化 / IOKit

| 项 | 内容 |
| --- | --- |
| 源码 | XNU `bsd/init/main.c`、`iokit/IOKit/IOKitLib.h`、`iokit/IOKit/IOService.cpp` 等；板级 kext 在 payload |
| 配置 | 根卷（System/Data）、`IOPlatformDevice` 匹配表、`Info.plist` 的 `IOClass`/`IOProviderClass` |
| 依赖 | 存储 kext（ShengUfs）、显示 kext、输入 kext、电源 kext |
| MRR 改点 | 先只加载“存储 + 显示 + 输入”最小 kext；GPU/音频/网络后置 |
| 障碍 | 任何一个 kext 的依赖不满足都会卡住启动；kext 签名/TrustCache 要正确 |

### 阶段 6：launchd → SpringBoard

| 项 | 内容 |
| --- | --- |
| 源码 | iPadOS 用户空间（闭源，来自合法 IPSW）；launchd plist、SpringBoard、backboardd |
| 配置 | System 卷只读、Data 卷种子（owner data）、TrustCache、AMFI patch |
| 依赖 | 根卷可挂载、Data 可写、显示/触摸 HID 已发布 |
| MRR 改点 | 分区（见 `hardware/storage.md`）；Data 种子需要 macOS；显示先用 GOP |
| 障碍 | **没有独立 iPadOS 根卷**；Data 种子需要 macOS；用户空间服务对 IOKit 接口敏感 |

## 3. MRR 的两条 UEFI 集成路线

| 路线 | 做法 | 优点 | 缺点 |
| --- | --- | --- | --- |
| A（推荐先试） | 在现有 `mrr-w29.dsc/fdf.inc` 里加 UniXNU 模块；或 SimpleInit 从 ESP 启动 `UniXNU.efi` | 复用已跑通的 UFS/面板/按键/内存图 | FD 体积紧；SimpleInit 加载能力待验证 |
| B | 新建 Mu-Silicium `mrr-w29Pkg` | 与上游结构一致 | 等于重做 UEFI bring-up，工作量大 |

## 4. 结论

MRR 的启动链不是“从零”，而是“把 UniXNU 的运行时挂到已有 UEFI 上”。**第一个可验证目标是：UEFI → UniXNU.efi → DarwinBoot → XNU 入口，能看到 XNU 日志/panic，哪怕没有根卷。** 在这之前不要讨论 SpringBoard/GPU/音频。

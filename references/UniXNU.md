# UniXNU 主项目研究报告

- 仓库：`https://github.com/UniXNU/UniXNU`
- 分支 / commit：`main` / `fdf81eaa832ce5c850d3c53c698407aa722a4653`
- 提交日期：2026-11-28
- 研究日期：2026-11-28
- 本地快照：WSL `~/ipados-research/repos/UniXNU`
- 证据等级：README、`docs/`、`devices.toml`、`package/UniXNUPkg/` 目录均已实际读取；未做全量编译。

## 1. 项目定位

UniXNU 是一个“在 ARM64 非 Apple 设备上启动真正的 XNU / iPadOS / macOS”的开源框架，不是模拟器，也不是主题。它的核心工作是把 Apple 的 XNU 内核按目标 iPadOS 版本预链接成 payload，再由自研 UEFI 驱动 `DarwinBoot` 装入内存并跳转；用户空间来自合法 iPadOS 恢复镜像的 System/Data 卷。

README 明确把“启动 iOS/iPadOS”和“启动 macOS”分开列设备，说明两条用户空间路径不同。本项目只关心 iPadOS 路径。

## 2. 仓库结构（实际目录）

```text
UniXNU/
├── unixnu                  # 顶层 CLI（fetch/build/payload/bootimg/status）
├── devices.toml            # 设备目录与组件清单
├── feeds.toml              # 外部源钉选（xnu、edk2、libplatform…）
├── profiles/               # OS profile（iPadOS 17.7.11 等）
├── package/UniXNUPkg/      # UEFI 侧：UniXNU App、UniXNUDxe、RamDiskDxe…
├── drivers/                # UEFI DXE 驱动子模块（DarwinBoot、ArmDTPlatform、GopFramebuffer…）
├── kits/                   # XNU kext / prelink kit（Adreno、平台 kit）
├── docs/                   # 官方文档，本报告主要证据
├── scripts/                # 构建、payload、镜像、检查脚本
└── tools/                  # 辅助工具
```

`drivers/` 下大多是 git 子模块（`.gitmodules` 实际列出 `ArmCpu`、`ArmDTPlatform`、`DarwinBoot`、`SoftwareAES`、`Adreno740`、`QcomGeniSpi`、`AppleKeyStoreState`、`AdrenoMetal`、`GopFramebuffer`、`RamBlock`、`VirtioMmioBlock` 等），所以单独下载主仓 tarball 不会带驱动源码；研究驱动要再取对应子模块。

## 3. 启动链（以 `docs/concepts/boot-chain.md` 为准）

```text
ABL / 厂商 bootloader
  └─ boot 分区: Android boot header + BootShim + UniXNU UEFI FD（gzip）
       └─ UEFI: PrePi → DXE → BDS
            └─ UniXNUDxe（注册启动项/加载 UniXNU App）
                 └─ UniXNU.efi（读 unixnu.toml、选 payload、装 ADT）
                      └─ DarwinBoot（校验 Mach-O、构造 boot args、跳 XNU）
                           └─ XNU: start.s → arm64_init → PE_arm_init → bsd_init
                                └─ IOKit 匹配 → 根卷挂载 → launchd
                                     └─ iPadOS 用户空间 → SpringBoard
```

关键点：

- **BootShim 不是 UEFI**，它是塞进 Android boot 镜像 kernel 槽的一小段位置无关代码，负责把压缩的 UEFI 固件解到内存并跳过去。因此 `boot` 分区只需要一个合法的 Android boot header；ABL 不校验内核内容。
- **UniXNU 的 UEFI 固件不是 OpenCore。** 它由 Mu-Silicium 平台包 + `UniXNUPkg` 组成，启动项、payload 选择和 ADT 注入都由 `UniXNUDxe` / `UniXNU.efi` 完成。
- **payload 是预链接内核 + kext + 固件 + TrustCache 的 FAT 容器**，不是单个 `kernel.macho`。dby_w09 的 payload 约 208 MB，预链接内核约 119 MB。
- **XNU 不直接认识 Linux DTB。** UEFI 阶段会把板级信息编译成 Apple Device Tree（ADT），通过 `EFI_DTB_TABLE` 或 boot args 交给 XNU；Linux DTS 只能作为“引脚/地址/时钟”的资料来源。

## 4. 设备适配模型

`devices.toml` 是设备总目录，每个设备条目声明：

- `soc`：SoC 源（如 `sm8250`），提供 CPU/GPU/UFS/GIC 等共享描述与内核补丁；
- `arch`：ARM64 / ARM64E；
- `os`：目标 iPadOS profile；
- `components`：该板启用的 UEFI 驱动与 XNU kit 清单；
- `package`：板级 UEFI 包（如 `dby_w09Pkg`）；
- `drivers`：板级驱动目录；
- `patches`：板级 XNU patch series。

设备仓库自身通常包含：

```text
board.toml        # 板级硬件参数、内存、芯片 ID、启动参数
porting.toml      # 移植状态、已知问题、组件启用/禁用
feeds.toml        # 该板钉选的 SoC/驱动 commit
dts/              # ADT 源（不是 Linux DTS）
patches/          # XNU / UEFI 补丁
package/          # 板级 UEFI 驱动（触摸、电源、音频…）
drivers/          # 板级 XNU kext（vendored）
```

## 5. iPadOS 系统文件从哪里来、怎么运行

- 系统文件来自 **合法授权的 iPadOS IPSW**（Apple 官方恢复镜像）。UniXNU 不提供、不分发 IPSW。
- 构建时从 IPSW 提取 `System`（只读系统卷）、`Data`（可写数据卷的种子）、`kernelcache`（用于预链接 ABI 对齐）、`TrustCache`、`DeviceTree` 等。
- `Data` 卷的种子（owner data / dsee）需要在 macOS 上生成；Linux 只能做部分提取。**没有 macOS 或等价环境，用户空间这一步走不通。**
- 启动时 XNU 挂载 System 与 Data，`launchd` 读取 launchd plist，启动 `SpringBoard`；锁屏、触摸、GPU 都是用户空间服务看到内核驱动后的结果。
- 因为 System 卷是只读的，所有“能不能用”最终取决于 XNU kext 是否把硬件暴露成 IOKit 服务，而不是 UEFI 是否把画面点亮。

## 6. 驱动组织

| 层 | 位置 | 作用 |
| --- | --- | --- |
| UEFI DXE 驱动 | `drivers/*` 子模块 | 提供 CPU、ADT、GOP 显示、UFS、HID、USB、GPU 固件加载等引导期服务 |
| XNU kext / kit | `kits/*`、设备 `drivers/*` | 内核态驱动：显示 scanout、触摸 HID、Adreno GPU、音频、网络、电源 |
| 板级 package | 设备 `package/*` | 厂商寄存器序列、引脚、PMIC、面板初始化 |
| 用户空间服务 | iPadOS 自带 | `launchd`、`SpringBoard`、`backboardd`、`wifid`、`bluetoothd` 等 |

**关键区分：UEFI 驱动负责“把系统载入并给 XNU 一个可用环境”；XNU kext 负责“系统跑起来后硬件还能用”。** 很多移植项目能亮锁屏但触控/GPU 不可用，就是因为只有前者。

## 7. 构建环境与流程（README/文档可确认的部分）

1. 安装依赖：Linux 构建工具链、`clang/ld.lld`、`dtc`、`python3`、`git`；Data 种子需要 macOS。
2. `./unixnu fetch` 拉取 profile 指定的 XNU、EDK2、libplatform 等源。
3. `./unixnu kernel` 应用 patch series，编译 XNU，生成预链接内核。
4. `./unixnu payload` 组装 FAT payload（内核 + kext + 固件 + TrustCache）。
5. `./unixnu bootimg` 生成 Android boot 镜像（BootShim + UEFI FD + payload 指引）。
6. 用 fastboot 刷 `boot`/`preload`，把 payload 放到约定分区。
7. 首次启动通过 UART/USB 日志观察；成功后再处理 Data 卷与用户空间。

具体命令以仓库 `docs/guide/` 为准；本报告不复制未验证的命令行。

## 8. 已确认的能力边界

- ✅ 真 XNU 内核可以编译、预链接、在非 Apple ARM64 设备上启动。
- ✅ iPadOS 17.7.11 用户空间可以在 SM8250 华为平板（dby_w09）上跑到锁屏。
- ✅ Adreno 650 可以通过 `AdrenoMetal → metal2vulkan → Turnip` 提供 Metal 设备（gts7xlwifi 已验证）。
- ✅ QCA6390 Wi-Fi / 蓝牙、UFS、音频在 gts7xlwifi 上已有可用实现。
- ❌ 没有“一键支持所有 SM8250 平板”的通用镜像；每块板都要自己的 UEFI 包、ADT、触摸/音频/电源驱动。
- ❌ 公开 XNU 源码不含 iPadOS 用户空间、系统 kext、固件、AMFI/TrustCache 私有组件。
- ❌ elish 目前没有可刷 UEFI；dby_w09 没有 GPU/音频/网络；gts7xlwifi 是唯一接近“全功能”的样板。

## 9. 对 MRR-W29 的直接含义

1. **启动链可以照搬 dby_w09 的华为路径**：BootShim → UEFI → UniXNUDxe → DarwinBoot → XNU。MRR 已有自己的 UEFI，可先尝试把 UniXNU App/驱动挂进现有固件，而不是从零做 Mu-Silicium 平台。
2. **SoC 层照搬 gts7xlwifi 的 SM8250 common**：CPU 簇、GIC、UFS 控制器、Adreno 650 的寄存器基址与固件加载方式可以复用；板级 PMIC/面板/触摸要换。
3. **不要期待“刷一个通用镜像”**。MRR 必须有自己的 `mrr-w29` 设备仓库、ADT、payload 和分区方案。
4. **分区是前置条件**。payload 放 `preload` 1400 MiB（`patch` 的 ESP 只有 33.2 MiB 空闲），但 iPadOS Data 卷必须有独立块设备；这一点比驱动更早决定项目能否进入用户空间。

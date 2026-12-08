# MRR-W29 移植策略与可复用/不可复用清单

- 研究日期：2026-11-28
- 证据：前 8 份 reference、7 份 hardware、`architecture/boot_chain.md`、`architecture/kernel.md`、`architecture/driver_architecture.md`。

## 1. 总体策略

**“借壳”而不是“重建”：**

1. **UEFI 借壳**：不新做 Mu-Silicium 平台，先把 UniXNU 运行时挂到 MRR 现有 EDK2 固件上；用 `preload` 1400 MiB 放 payload（2026-11-29 定案，见 [`../roadmap/phase_2_payload_preload.md`](../roadmap/phase_2_payload_preload.md)），`patch` 里正在用的 ESP 保持不动，不动 userdata。
2. **内核借壳**：用 UniXNU 的 iPadOS 17.7.11 profile + dby_w09 的华为启动链经验 + gts7xlwifi 的 SM8250 common，生成 MRR 的 ADT/预链接内核。
3. **驱动借壳**：UFS/显示/HID 框架用 UniXNU；GPU/Wi-Fi/蓝牙用 gts 的 vendored 驱动；触摸/音频/电源板级部分新写。
4. **系统借壳**：iPadOS 用户空间来自合法 IPSW；Data 种子在 macOS 生成；不下载/分发未授权固件。

## 2. 可复用代码清单（“能拿过来改”的）

| 代码/组件 | 来源 | 复用方式 | 需要改什么 |
| --- | --- | --- | --- |
| `ShengUfs` SM8250 stream | `FFT-infra/NativeUfs-alioth@ab54059` | 直接作为 UFS kext/驱动基线 | MRR 的分区号、UFS 时钟/电源、LUN |
| `ShengHidInput` | `UniXNU/ShengHidInput@5f3a37c` | HID 发布层 | 无（板级核心填 `native_touch_*`） |
| `GopFramebuffer` / `NativeLegacyDisplay` | `UniXNU/GopFramebuffer@066c8d8` | 显示 scanout | MRR 1600×2560、stride 6400、旋转 |
| `ArmCpu`（簇类型/多核） | `xVanTuring/ArmCpu@a9c4585`（dby 钉） | CPU 启动/簇注册 | MRR 4+3+1 topology、IPI 基址 |
| `ArmDTPlatform` | UniXNU 子模块 | ADT 生成 | MRR 的 DTS/ADT 节点 |
| `Adreno650` kext | gts7xlwifi `drivers/` | GPU 内核态 | MRR GMU 固件、SMMU、电源、scanout |
| `AdrenoMetal` + `metal2vulkan` + Turnip | UniXNU/gts/Mesa | Metal 用户空间 | MRR GPU ID/固件、iPadOS 签名 |
| `NativeWifi`（QCA6390） | gts7xlwifi `drivers/` | Wi-Fi kext | MRR PCIe/GPIO/固件/校准 |
| `NativeBluetooth` / BlueTool | gts7xlwifi `drivers/` | 蓝牙 | MRR UART/固件/校准 |
| `T970Audio` 的 ADSP/APR/AFE 框架 | gts7xlwifi `drivers/` | 音频框架 | 换 AW88262、TDM slot、四扬声器路由 |
| `QcomXnuUsbDebug` | `FFT-infra/QcomXnuUsbDebug@ab6e363` | 调试控制台 | MRR USB 配置 |
| MRR 的 UEFI 平台文件 | `H:\matepad-linux\edk2-src\` | UEFI 基础 | 加 UniXNU 模块、裁剪体积 |
| MRR 的 Linux 驱动寄存器知识 | `H:\matepad-linux` | 写 kext 的金标准 | 代码不能直接编译，需重写 |

## 3. 不可复用代码清单（“看着像，但不能拿”的）

| 代码/对象 | 为什么不能直接用 |
| --- | --- |
| elish 的 UEFI/boot 镜像 | elish 没有可刷 UEFI，`elishPkg` 未完成 |
| dby_w09 的触摸驱动（Novatek SPI） | MRR 是 Goodix GT7382（I2C），总线/协议不同 |
| dby_w09 的音频（TFA9874） | MRR 是 AW88262；dby 音频本身未实现 |
| dby_w09 的 `userdata` 根卷方案 | MRR 的 userdata 有 Arch 16 GiB 根镜像；照做会丢系统 |
| gts 的 MAX77705 电源驱动 | MRR 是 PM8150B；PMIC 不同 |
| gts 的 CS35L41 音频驱动 | MRR 是 AW88262；功放不同 |
| gts 的 2800×1752 面板/DSI 配置 | MRR 是 OTM1901A 1600×2560 双 4-lane |
| Linux 的 `platform_driver`/DTB | XNU 是 IOKit/ADT，不能直接编译/加载 |
| OpenCore 的 `config.plist`/kext 注入 | x86 Hackintosh 方案，不适用于 ARM64 XNU |
| 任何 iPadOS IPSW 的“修改版” | 合法性/完整性风险；必须用官方授权来源 |

## 4. 构建环境

| 用途 | 环境 | 说明 |
| --- | --- | --- |
| 仓库管理/文档 | Windows `H:\matepad-linux\port\MRR-W29-iPadOS` | 本阶段产物 |
| 源码快照/分析 | WSL `Ubuntu-22.04` `~/ipados-research` | 已放 4 个 UniXNU 仓库 |
| XNU/UEFI 编译 | Linux（WSL 或独立 Ubuntu） | 需要 clang/ld.lld/dtc/python3；磁盘 ≥ 50 GB |
| iPadOS 提取/Data 种子 | **macOS** | `hdiutil`/APFS/owner data；Linux 不能完整替代 |
| 刷机/日志 | Windows + fastboot/UART | 本阶段禁止刷机 |

## 5. 设备仓库骨架（建议）

```text
mrr-w29/
├── board.toml            # chip_id/board_id/ramdisk/preload/分区/内存
├── porting.toml          # 状态、组件、已知问题
├── feeds.toml            # sm8250 common / ShengUfs / ArmCpu 钉选
├── dts/
│   ├── mrr-w29.dts       # ADT 源，不是 Linux DTS
│   └── mrr-w29.dtsi
├── patches/
│   ├── xnu/              # arch/soc/device 分层
│   └── uefi/
├── package/              # 板级 UEFI 驱动（GOP/触摸/电源）
└── drivers/              # 板级 XNU kext（vendored）
```

## 6. 阶段策略

| 阶段 | 核心动作 | 不做的事 |
| --- | --- | --- |
| P1 研究 | 建仓库、ADT 草稿、payload 规划、UEFI 集成方案 | 不刷机、不动分区 |
| P2 启动 | 现有 UEFI 加载 `UniXNU.efi`，XNU 跑到日志/panic | 不挂根卷、不写驱动 |
| P3 硬件 | 显示 GOP 锁屏、触摸、Wi-Fi、GPU | 不碰 userdata |
| P4 日常 | 切 32 GB userdata、Data 种子、音频/电源 | 不承诺“完美” |

## 7. 结论

MRR 的移植策略应是“**最小改动、分层借壳、每层可回滚**”。最忌讳两件事：一开始就重做 UEFI/Mu-Silicium 平台；一开始就切 userdata 分区。先把 XNU 跑起来，再谈硬件和日常。

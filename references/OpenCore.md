# OpenCorePkg 研究报告

- 仓库：`https://github.com/acidanthera/OpenCorePkg`
- 分支 / commit：`master` / `ebea824880706ac9faa8ee45604245de62be658b`
- 提交日期：2026-11-02
- 研究日期：2026-11-28
- 已核验路径：`Docs/Configuration.tex`、`Platform/OpenCore/OpenCore.inf`、`Library/OcBootManagementLib` 均存在。
- 定性：**x86 Hackintosh 生态的 UEFI 引导管理器，不是 UniXNU 在 ARM64 Snapdragon 上使用的方案。**

## 1. 它做什么

OpenCore 是“在非 Apple x86 主板上模拟 Mac 固件环境”的引导器，核心能力：

- 读取 `config.plist`，按 ACPI/DeviceProperties/Kernel/UEFI 分区配置；
- 注入/替换 ACPI 表（DSDT/SSDT），伪造 SMBIOS；
- 注入 kext（x86 macOS 内核扩展），绕过 SIP/AMFI；
- 管理 NVRAM、启动项、Bless、Recovery；
- 提供 UEFI 驱动加载顺序、日志、调试。

这些能力是为 **x86 + Apple `boot.efi` + macOS** 设计的，不是为 ARM64 + XNU 直接启动设计的。

## 2. 与 UniXNU 的关系

**UniXNU 不是 OpenCore。** 两者只在“UEFI 驱动 + 启动项管理 + 配置校验 + 日志”这一层有相似性：

| 能力 | OpenCore | UniXNU |
| --- | --- | --- |
| 配置格式 | `config.plist` | `unixnu.toml` |
| 启动对象 | macOS `boot.efi` / Recovery | 自研 `DarwinBoot` + 预链接 XNU |
| 内核注入 | kext 注入（x86） | XNU patch series + prelink kit |
| 设备描述 | ACPI 表 + DeviceProperties | ADT（Apple Device Tree） |
| 目标架构 | x86_64 | ARM64 / ARM64E |
| 安全绕过 | SIP/AMFI/NVRAM | TrustCache/AMFI patch + owner data |
| 适用平台 | Intel/AMD 主板 | Snapdragon/Exynos/Apple Silicon 等 |

把 OpenCore 的 `config.plist` 或 kext 注入方案套到 MRR 上，**不会让 XNU 启动**；反而会引入 x86 假设（ACPI、SMBIOS、`boot.efi` 路径）。

## 3. 可以借鉴的部分

1. **配置校验思路**：OpenCore 的 `ocvalidate` 对配置项做静态检查；UniXNU 的 `unixnu status --json` 也是同类思路。MRR 应建立自己的 `mrr-w29.toml` 校验脚本（必填字段、分区号、payload 大小、ADT 路径）。
2. **UEFI 驱动加载顺序**：OpenCore 的 `UEFI/Drivers` 顺序、依赖、`LoadEarly` 概念，可参考来排 `UniXNUDxe`、`DarwinBoot`、`GopFramebuffer` 的加载顺序。
3. **日志与 panic 可视化**：OpenCore 的 `Misc/Debug` 日志级别、`Display` 文本输出，可借鉴到 MRR 的 UEFI 阶段“没有 UART 时如何看日志”。
4. **启动项管理**：OpenCore 的 `Bless`/`Boot` 菜单模型，可参考到 SimpleInit 菜单与 `UniXNU.efi` 的启动项注册。

## 4. 不能借鉴的部分

- ❌ ACPI 表注入 / DSDT 替换：ARM64 平台用 ADT，不用 ACPI。
- ❌ SMBIOS 伪造：XNU 在 ARM64 上不走 Mac 机型表。
- ❌ x86 kext 注入：XNU kext 是 ARM64 Mach-O，且需要 prelink/ABI 对齐。
- ❌ `boot.efi` 链：UniXNU 用 `DarwinBoot` 直接跳 XNU，不经过 Apple `boot.efi`。
- ❌ SIP/AMFI 的 x86 绕过：iPadOS 用 TrustCache/owner data/AMFI patch，机制不同。
- ❌ OpenCore 的“万能配置”：它不包含 Snapdragon 的 UFS、GIC、ADSP、QCA6390 驱动。

## 5. 对 MRR-W29 的结论

**不要把 OpenCore 作为启动方案。** 它只能作为“UEFI 工程化”的参考：配置校验、驱动顺序、日志、启动项。MRR 的启动链必须按 UniXNU 的 `BootShim → UniXNUDxe → UniXNU.efi → DarwinBoot → XNU` 来做；任何“用 OpenCore 引导 iPadOS”的说法都没有源码证据，属于误判。

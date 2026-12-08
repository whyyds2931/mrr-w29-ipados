# 驱动架构：UEFI 驱动、XNU kext 与用户空间的分工

- 研究日期：2026-11-28
- 证据：UniXNU `devices.toml` 组件清单、`package/UniXNUPkg/`、`drivers/` 子模块、`docs/drivers/overview.md`；gts/dby 仓库 `feeds.toml`。

## 1. 三层结构

```text
┌─────────────────────────────────────────────────────────┐
│ 用户空间（iPadOS）                                        │
│  SpringBoard / backboardd / wifid / bluetoothd / mediaserver│
│  只认 IOKit 服务，不直接碰硬件                             │
├─────────────────────────────────────────────────────────┤
│ XNU kext（内核态驱动）                                     │
│  存储 / 显示 / 触摸 / GPU / 音频 / 网络 / 电源              │
│  通过 IOPlatformDevice 匹配，发布 IOService                │
├─────────────────────────────────────────────────────────┤
│ UEFI DXE 驱动（引导期）                                    │
│  UFS / GOP / HID / PCIe / ADT / DarwinBoot / 固件加载       │
│  负责“把系统载入 + 给 XNU 一个可用环境”                     │
└─────────────────────────────────────────────────────────┘
```

**边界原则：**

- UEFI 驱动负责“一次性初始化”和“引导期可用”；`ExitBootServices` 后大部分服务消失。
- XNU kext 负责“系统运行期持续可用”；不能依赖 UEFI BootServices。
- 用户空间只通过 IOKit 服务访问硬件；不要指望 userland 直接 `mmap` 寄存器（iPadOS 沙箱/权限不允许）。

## 2. MRR 需要的组件清单

| 层 | 组件 | 参考 | MRR 状态 | 优先级 |
| --- | --- | --- | --- | --- |
| UEFI | UniXNUDxe / UniXNU.efi | UniXNU | 未集成 | P1 |
| UEFI | DarwinBoot | UniXNU/DarwinBoot | 未集成 | P1 |
| UEFI | ArmDTPlatform | UniXNU | 未集成 | P1 |
| UEFI | GopFramebuffer | UniXNU | 可用（MRR GOP 已有） | P1 |
| UEFI | ShengUfs | FFT-infra/NativeUfs-alioth | 未集成 | P2 |
| UEFI | ShengHidInput | UniXNU | 未集成 | P2 |
| XNU | 平台 kext（ArmDTPlatform/ArmCpu） | dby/gts | 未写 | P2 |
| XNU | 显示（NativeLegacyDisplay/GOP） | dby/gts | 未写 | P2 |
| XNU | 触摸 GT7382 核心 | 无（需新写） | 未写 | P3 |
| XNU | Adreno650 GPU | gts | 未移植 | P4 |
| XNU | AW88262 音频 | 无（需新写） | 未写 | P5 |
| XNU | QCA6390 Wi-Fi/BT | gts | 未移植 | P4 |
| XNU | PM8150B 电源/充电 | 无（需新写） | 未写 | P6 |

## 3. 组件仓库映射

| 组件 | 仓库/路径 | 许可证/备注 |
| --- | --- | --- |
| `ShengUfs` | `FFT-infra/NativeUfs-alioth@ab54059` | BSD-2-Clause；SM8250 UFS stream |
| `ShengHidInput` | `UniXNU/ShengHidInput@5f3a37c` | BSD-2-Clause-Patent；HID 发布 |
| `GopFramebuffer` | `UniXNU/GopFramebuffer@066c8d8` | GOP scanout |
| `ArmCpu` | `UniXNU/ArmCpu@9066b53` 或 `xVanTuring/ArmCpu@a9c4585` | dby 用后者修簇类型/多核 |
| `Adreno650` | gts 仓库 `drivers/`（vendored） | 需按 MRR 改固件/电源 |
| `AdrenoMetal` | `UniXNU/AdrenoMetal` | Metal → Vulkan 桥 |
| `T970Audio` | gts 仓库 `drivers/` | CS35L41；MRR 要换 AW88262 |
| `NativeWifi` | gts 仓库 `drivers/` | QCA6390/ath11k |
| `QcomXnuUsbDebug` | `FFT-infra/QcomXnuUsbDebug@ab6e363` | CDC-ACM 调试控制台 |

## 4. 从 Linux 驱动到 XNU kext 的转换步骤

1. **提取硬件事实**：地址、中断、GPIO、时钟、电源域、寄存器序列、初始化表；用 Linux `devmem`/`i2c` 复现并记录。
2. **写 ADT 节点**：`reg`、`interrupts`、`interrupt-parent`、`clocks`、`power-domains`、`compatible`（Apple 风格）。
3. **写 IOKit kext**：`IOService` 子类，`start()` 里映射内存/申请中断/上电；`setPowerState()` 管理电源。
4. **发布服务**：`IOService::registerService()`，让用户空间/上层 kext 匹配。
5. **处理并发/中断**：XNU 的 `IOInterruptEventSource`/工作循环与 Linux 线程模型不同。
6. **打包/签名**：kext 进 payload，TrustCache/AMFI 要正确。
7. **验收**：先“加载不 panic”，再“寄存器可读”，再“功能可用”。

**不要做的事：** 把 Linux 的 `probe()` 直接改成 `start()`；把 `ioremap` 改成直接指针；把 Linux 的 `regulator` 框架照搬（XNU 没有）。

## 5. 驱动复用矩阵（详见 `feasibility/driver_matrix.md`）

| 硬件 | 可复用代码 | 可复用知识 | 必须新写 |
| --- | --- | --- | --- |
| UFS | `ShengUfs` SM8250 stream | 分区/时钟 | 分区号/board.toml |
| 显示 | `GopFramebuffer`/`NativeLegacyDisplay` | OTM1901A 时序/背光 | 原生 DSI/背光 kext（可选） |
| 触摸 | `ShengHidInput` | GT7382 寄存器/帧格式 | GT7382 I2C 核心 |
| GPU | gts Adreno650 kext + AdrenoMetal | A650 固件/电源 | MRR 固件/内存图/scanout |
| 音频 | gts ADSP/APR/AFE 框架 | AW88262 寄存器/TDM slot | AW88262 功放/路由 |
| Wi-Fi/BT | gts NativeWifi/BlueTool | QCA6390 固件/校准 | MRR PCIe/GPIO/固件 |
| 电源 | gts 电源框架（MAX77705） | PM8150B 寄存器 | SPMI/charger/fuel gauge/suspend |

## 6. 结论

MRR 的驱动工作应按“**UEFI 先通 → 最小 XNU kext → 触摸/显示 → GPU/无线 → 音频/电源**”分层推进。每一层都要有独立的验收点；不要把“UEFI 能启动”误当成“XNU 驱动可用”。

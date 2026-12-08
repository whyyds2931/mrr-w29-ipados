# MRR-W29 驱动适配矩阵

- 研究日期：2026-11-28
- 证据：`architecture/driver_architecture.md`、`hardware/*`、gts/dby 仓库、MRR 本地文档。
- 工作量：S（1–3 天）/ M（1–2 周）/ L（2–6 周）/ XL（>6 周），按“有参考、能调试”估算，不含等待硬件/固件。

## 1. 总矩阵

| 模块 | 现有参考实现 | MRR 现状 | 工作量 | 风险 | 说明 |
| --- | --- | --- | --- | --- | --- |
| UEFI | MRR 现有 edk2-msm；dby 的 Mu-Silicium | 可用（启动 Linux） | M | 中 | 集成 UniXNU 模块/体积；不需重做 UEFI |
| XNU 启动 | dby/gts 的 ADT + DarwinBoot | 未开始 | L | 中高 | ADT/内存图/预链接；同 SoC 有先例 |
| 显示屏 | dby GOP；gts 原生 DSI | Linux 已工作；XNU 未开始 | M（GOP）/ L（原生 DSI） | 中 | 先 GOP 锁屏；原生 DSI/背光后置 |
| 触摸屏 | dby ShengHidInput；gts STM 核心 | Linux 已工作；XNU 无 Goodix | L | 高 | GT7382 固件/校准未知 |
| GPU | gts Adreno650 + AdrenoMetal | Linux 已工作；XNU 未开始 | XL | 高 | 同 GPU；固件/内存/签名 |
| 音频 | gts T970Audio（CS35L41） | Linux 已工作；XNU 未开始 | XL | 高 | AW88262 + QRTR/APR 新写 |
| Wi-Fi | gts NativeWifi（QCA6390） | Linux 已工作；XNU 未开始 | L | 中高 | 同模组；固件/校准/PCIe |
| 蓝牙 | gts BlueTool（QCA6390） | Linux 已工作；XNU 未开始 | M–L | 中高 | UART/固件/校准 |
| UFS | ShengUfs SM8250 stream | Linux 已工作；XNU 未开始 | M | 中 | 同控制器；分区号/时钟 |
| 电源管理 | gts MAX77705（不同 PMIC） | Linux s2idle；deep sleep 未验证 | XL | 高 | SPMI/PM8150B/充电/休眠 |

## 2. 逐项说明

### UEFI（M，中）

- 参考：MRR 自己的 `mrr-w29.dsc/fdf.inc`；dby 的 `uefi-dby_w09` 只作结构参考。
- 工作：加 `UniXNUPkg`/`DarwinBoot`/`ArmDTPlatform`；或 SimpleInit 从 ESP 加载 `UniXNU.efi`；确认 `EFI_DTB_TABLE`/payload 读取；裁 FD 体积。
- 风险：FD 超 6.11 MB；SimpleInit 加载能力；`AutoReturnDxe` 空壳崩溃。

### XNU 启动（L，中高）

- 参考：dby 的华为启动链、gts 的 SM8250 common/ADT。
- 工作：MRR ADT（CPU/GIC/UART/UFS/PMIC/panel/touch）、内存图、预链接内核、DarwinBoot 日志。
- 风险：ADT 错一个 `reg` 就 panic；4K 页/内存 carveout；`chip_id`/`board_id` 未知。

### 显示屏（M/L，中）

- 参考：dby 的 GOP + CPU 渲染；gts 的原生 DSI/GPU scanout。
- 工作：GOP 继承/`NativeLegacyDisplay`；1600×2560/stride 6400；旋转；背光固定；原生 DSI 后置。
- 风险：原生竖屏 vs 横屏 UI；双 DSI/双 RT8555；GPU 未移植时性能低。

### 触摸屏（L，高）

- 参考：`ShengHidInput` 框架；dby/gts 的板级触摸核心（控制器不同）。
- 工作：GT7382 I2C kext：L13 上电、GPIO38 复位、GPIO39/irq257、10 点帧解析、坐标变换、HID 发布。
- 风险：固件/校准来源；XNU I2C/GPIO 模型；旋转坐标。

### GPU（XL，高）

- 参考：gts 的 Adreno650 kext、AdrenoMetal、Turnip。
- 工作：换 MRR GMU 固件、SMMU、电源/时钟、内存 carveout、scanout、用户空间签名。
- 风险：GPU hang/SoC reset；固件版本；内存图；iPadOS 签名。

### 音频（XL，高）

- 参考：gts 的 ADSP/APR/AFE 框架；MRR Linux 的 AW88262/TDM 配置。
- 工作：ADSP/PAS、APR/QRTR、AFE/TDM（4 slot/32-bit/6.144 MHz）、四颗 AW88262、扬声器/麦克风路由、校准。
- 风险：QRTR 缺失；功放固件；slot 映射；扬声器保护。

### Wi-Fi（L，中高）

- 参考：gts 的 NativeWifi/QCA6390。
- 工作：PCIe 枚举、PMU 电源/GPIO、ath11k kext、MRR 固件/校准、iPadOS `wifid` 接口。
- 风险：校准不能跨机；PCIe 链路；电源时序。

### 蓝牙（M–L，中高）

- 参考：gts 的 BlueTool/QCA6390。
- 工作：UART 引脚/波特率/流控、固件、`bluetoothd` 接口。
- 风险：UART 栈缺失；固件/校准；iPadOS 服务。

### UFS（M，中）

- 参考：`ShengUfs` SM8250 stream（dby 钉 `NativeUfs-alioth@ab54059`）。
- 工作：MRR 分区号/LUN、UFS 时钟/电源、ADT 节点；根卷/Data 分区。
- 风险：分区表/容量；与 iPadOS 根卷方案耦合。

### 电源管理（XL，高）

- 参考：gts 的电源框架（但 PMIC 是 MAX77705）。
- 工作：SPMI/PM8150B、charger/fuel gauge、电源键/唤醒源、CPU idle、电源域、GPU/ADSP 投票、热管理。
- 风险：deep sleep 无先例；SPMI 驱动缺失；电池安全；唤醒源。

## 3. 优先级排序

```text
P1  UEFI 集成 → XNU 启动 → UFS（根卷可失败）
P2  GOP 显示 → 触摸 → Wi-Fi
P3  GPU → 蓝牙
P4  音频 → 电源/休眠
```

**不要并行开工所有 XL 项。** GPU/音频/电源都是“调试周期长、依赖硬件状态”的模块，必须在前一层稳定后再做。

## 4. 结论

MRR 的驱动矩阵呈现明显的“两头难”：

- **最容易**：UEFI 集成、UFS、Wi-Fi（有同平台/同模组参考）；
- **最困难**：触摸（无 Goodix 驱动）、音频（AW88262 + QRTR）、电源（PM8150B deep sleep）、GPU（板级改动大）。

这与“先锁屏、再外设、最后电源”的路线一致。

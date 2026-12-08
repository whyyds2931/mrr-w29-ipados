# UniXNU-gts7xlwifi（三星 Galaxy Tab S7+，SM8250）研究报告

- 实际仓库：`https://github.com/rui12366B/UniXNU-gts7xlwifi`
- 用户给的 URL：`https://github.com/UniXNU/UniXNU-gts7xlwifi`（404，不存在）
- 分支 / commit：`main` / `88b34f97100a01aab4ea6b86dc9c748b2114c382`
- 提交日期：2026-11-11
- 研究日期：2026-11-28
- 本地快照：WSL `~/ipados-research/repos/UniXNU-gts7xlwifi`
- 证据：README 全文、`feeds.toml`、`board.toml`、`docs/devices/gts7xlwifi.md`。

## 1. 为什么它是“功能实现”的最佳样板

gts7xlwifi 是目前 UniXNU 生态里最接近“日常可用”的 SM8250 平板：GPU、音频、Wi-Fi/蓝牙、电池、摄像头、S Pen 都有真实实现，而且不是“只亮个屏”。它的 SoC 是 SM8250（Tab S7+ 为 Snapdragon 865+ 平台），GPU 是 **Adreno 650**，与 MRR-W29 是同一颗 GPU。

## 2. 硬件与启动配置

| 项 | 值 |
| --- | --- |
| 设备 | Samsung Galaxy Tab S7+ Wi-Fi（`gts7xlwifi`） |
| SoC | SM8250（Snapdragon 865+ 平台） |
| 内存 | 6 GB（XNU 下约 6.7 GB 可见） |
| 存储 | UFS；iPadOS 根卷/Data 放在原 Windows 分区 `sda39` |
| 显示 | 12.4" 2800×1752 AMOLED，双 DSI；当前默认 60 Hz，120 Hz/可变刷新待办 |
| 触摸 | STM FTS（`fts1ba90a`），I2C5，100/120 Hz，4096 级压感，支持橡皮擦 |
| 音频 | 4× CS35L41（I2C6）+ Q6 ADSP/APR/AFE，TDM；扬声器分组、麦克风、校准 |
| Wi-Fi | QCA6390（ath11k），PCIe |
| 蓝牙 | QCA6390，UART；BlueTool/WiFi 服务 |
| 电源 | MAX77705 电池/充电/ fuel gauge；suspend/resume 已实现 |
| GPU | Adreno 650 原生 XNU kext + `AdrenoMetal`（Metal → metal2vulkan → Turnip） |
| 其他 | 摄像头、GNSS、S Pen 均有实现 |
| UEFI | Mu-Silicium 风格平台（README“Firmware boot message”节） |

## 3. 启动与驱动结构

```text
UEFI (Mu-Silicium gts7xlwifi platform)
  └─ UniXNUDxe / UniXNU.efi
       ├─ payload（内核 + kext + 固件 + TrustCache）
       ├─ ADT（gts7xlwifi dts）
       └─ DarwinBoot → XNU
            ├─ ShengUfs：根卷/Data 在 sda39
            ├─ GopFramebuffer / NativeLegacyDisplay：GOP scanout
            ├─ Adreno650 kext + AdrenoMetal：GPU
            ├─ T970Audio：ADSP/APR + CS35L41
            ├─ NativeWifi / QCA6390：ath11k
            ├─ NativeBluetooth：BlueTool
            └─ MAX77705：电池/充电/休眠
```

`feeds.toml` 显示它不是“全自研”：

- SM8250 common 钉 `FFT-infra/UniXNU-sm8250-common@166235ec`；
- `ShengUfs` 使用 `FFT-infra/NativeUfs-alioth@ab54059` 的 SM8250 stream；
- `ShengHidInput` 用 `UniXNU/ShengHidInput@5f3a37c`，板级触摸核心填 `native_touch_*`；
- `GopFramebuffer` 用 `UniXNU/GopFramebuffer@066c8d8`，板级 `NativeLegacyDisplay::start` 里做面板标记；
- `ArmCpu` 用 `UniXNU/ArmCpu@9066b53`，并针对 T970 安全固件的 SPI IPI 做了 INTID 调整；
- `QcomXnuUsbDebug` 用 `FFT-infra/QcomXnuUsbDebug@ab6e363` 提供 CDC-ACM 调试控制台。

这说明：**gts 的“全功能”是多个可复用组件拼出来的，不是一块板从零写到底。** MRR 可以按组件拆开复用。

## 4. 对 MRR-W29 的直接可复用项

| 组件 | 复用度 | 说明 |
| --- | --- | --- |
| Adreno 650 GPU kext + AdrenoMetal | **高** | 同一颗 GPU；MRR 需要换 GMU 固件、SMMU、时钟/电源投票、面板 scanout 绑定 |
| QCA6390 Wi-Fi（ath11k） | **高** | MRR 设备树也是 `pci17cb,1101`，同一模组；需换 PCIe 电源/GPIO/固件路径 |
| QCA6390 蓝牙（BlueTool） | **高** | 同一 combo；MRR Linux BlueZ 已工作，固件/校准可从本机取 |
| `ShengUfs` SM8250 stream | **高** | 同一 UFS 控制器；分区号/容量不同 |
| `GopFramebuffer` + `NativeLegacyDisplay` | **高（框架）** | MRR 已有 1600×2560 GOP；面板初始化可先交给 UEFI，XNU 只做 scanout |
| `ShengHidInput` | **高（框架）** | MRR 的 GT7382 需要新板级核心，但 HID 发布接口可复用 |
| `ArmCpu` 多核/簇 | **高** | MRR 4+3+1 簇，需按本机 topology 填 |
| `T970Audio` | **中** | ADSP/APR/AFE 框架可参考；CS35L41 换成 AW88262，TDM slot 映射要重写 |
| MAX77705 电池/充电 | **低** | MRR 是 PM8150B + qcom-battery，PMIC 不同 |
| 摄像头/S Pen | **低** | MRR 是 S5K3L6 后摄，S Pen 不适用 |

## 5. 已知限制（不能忽略）

- 内存只有 6.7 GB 可见（6 GB 机型），说明内存图仍有保留区未完全处理；
- 120 Hz / 可变刷新未完成，当前 60 Hz；
- 音频虽然可用，但不同扬声器组/校准仍依赖板级参数；
- Wi-Fi/蓝牙依赖 QCA6390 固件与校准，换板必须重新取；
- 根卷/Data 放在 `sda39`，是“牺牲原 Windows 分区”的方案，不是通用双系统方案；
- 摄像头/S Pen 的可用不等于 MRR 的 S5K3L6 可用。

## 6. 对 MRR 的启示

1. **GPU 不是“从零”：** 直接以 gts 的 Adreno650 kext + AdrenoMetal 为基线，改 MRR 的 GMU 固件、SMMU、时钟和显示绑定，工作量从“写驱动”降为“移植驱动”。
2. **Wi-Fi/蓝牙是最高性价比的复用：** 同 QCA6390，只要 PCIe/GPIO/固件路径对上，可能比触摸/音频更早可用。
3. **音频要按 MRR 的 Linux 成果重写板级部分：** ADSP/APR 框架用 gts 的，AW88262 的 I2C 初始化、TDM slot、四扬声器映射用 MRR 本地文档。
4. **分区方案不能照抄 `sda39`：** MRR 没有可牺牲的 Windows 分区；必须走 `userdata` 缩容或另找块设备。
5. **先做“CPU 渲染锁屏”，再做 GPU：** dby 的 GOP 路径更简单，适合第一阶段；GPU 是第二阶段。

## 7. 结论

gts7xlwifi 是 MRR 的“硬件实现字典”：GPU、Wi-Fi/蓝牙、UFS、HID 框架都能找到可复用代码或接口。但它不是“MRR 的镜像模板”：PMIC、面板、触摸、音频功放、分区都不同。正确用法是**按组件拆借**，而不是整仓照搬。

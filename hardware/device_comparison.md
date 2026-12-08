# 四台平板硬件对照表

- 研究日期：2026-11-28
- 证据来源：MRR 本地文档与 DTS；elish/dby_w09/gts7xlwifi 仓库 README、`board.toml`、`porting.toml`、`feeds.toml`、UniXNU `docs/devices/*.md`。
- 图例：✅ 完全相同（可直接复用）；⚠️ 同平台但配置不同（可参考，需改）；❌ 完全不同（需新写）；❓ 未确认（仓库无证据）。

## 1. 总表

| 字段 | MRR-W29 | elish（小米平板 5 Pro） | dby_w09（MatePad 11） | gts7xlwifi（Tab S7+） | 差异判定 |
| --- | --- | --- | --- | --- | --- |
| SoC | SM8250-AC / Snapdragon 870 | SM8250-AC / Snapdragon 870 | SM8250 / Snapdragon 865 | SM8250 / Snapdragon 865+ 平台 | MRR 与 elish ✅；与 dby/gts ⚠️ 同平台不同版本 |
| CPU | 8 核，Linux 呈现 4+3+1 簇（A55×4 / A77×3 / A77×1） | 8 核，同架构；簇配置未在仓库逐项确认 | 8 核，同架构 | 8 核，同架构 | ⚠️ 架构相同，频率/簇配置需按 ADT 逐项核对 |
| GPU | Adreno 650，Linux 670 MHz | Adreno 650 | Adreno 650 | Adreno 650 | ✅ GPU 型号相同；驱动只有 gts 有实现 |
| UEFI | **已有可用 EDK2 固件**：BootShim + `SM8250_UEFI.fd`（7,340,032 B），SimpleInit 可启动 Linux | ❌ 仅有脚手架，`elishPkg` 未完成，无可刷固件 | ✅ Mu-Silicium `uefi-dby_w09`（`423e222`） | ✅ Mu-Silicium 风格平台 | MRR 与 dby/gts ⚠️ 都能 UEFI，但平台包不同；elish ❌ |
| 内存 | 8 GB（本机 `free` 7.7 GB） | 6/8 GB | 6 GB（XNU 下可用约 3 GB） | 6 GB（XNU 下约 6.7 GB 可见） | ⚠️ 容量/内存图不同 |
| 存储 | UFS，Samsung KLUDG4UHDB-B2D1；`patch` 256 MiB、`userdata` F2FS | UFS，2-lane，QMP v4；容量未固定 | UFS，128 GB；`preload` 208 MB payload | UFS；iPadOS 根/Data 在原 Windows 分区 `sda39` | ⚠️ 同 UFS 控制器，容量/分区完全不同 |
| 显示屏 | AUO OTM1901A，10.8"，1600×2560，双 DSI 各 4 lane，RGB888，60 Hz；背光 RT8555×2 | 11"，1600×2560（双 CPhY 800×2560），3-lane，120 Hz；KTZ8866 | 10.95"，2560×1600，60/90/120 Hz；面板型号未在仓库确认 | 12.4"，2800×1752 AMOLED，双 DSI；当前 60 Hz | ❌ 面板/时序/背光全不同；仅“高分辨率 LCD”这一点相同 |
| 触摸 | Goodix GT7382，I2C13 @0x5d，IRQ GPIO39，10 点，120 Hz | Novatek NT36523，SPI | Novatek，SPI（`ShengNovatekTouch`） | STM FTS（`fts1ba90a`），I2C5，100/120 Hz，4096 级压感 | ❌ 控制器/总线/协议全不同 |
| 音频 | 4× AW88262（I2C 0x30–0x33）+ Q6 ADSP，Primary TDM 4 slot/32-bit/6.144 MHz | 未在仓库确认 | TFA9874×4，未开始 | 4× CS35L41（I2C6）+ Q6 ADSP/APR/AFE，TDM，已工作 | ⚠️ DSP 框架同平台，功放/通道映射完全不同 |
| Wi-Fi | QCA6390（PCIe `17cb:1101`，ath11k） | 未在仓库确认 | 未开始；`porting.toml` 明确“No network component” | QCA6390（ath11k），已工作 | MRR 与 gts ✅ 同模组；elish/dby ❓ |
| 蓝牙 | QCA6390 combo；Linux BlueZ A2DP 已实测 | 未在仓库确认 | 未开始，`bluetoothd` 被 `sheng-disable-jobs` 禁用 | QCA6390，BlueTool，已工作 | MRR 与 gts ✅ 同模组；elish/dby ❓ |
| 电源 | PM8150 + PM8150B + PM8150L；PM8150B charger/fg；Linux 仅 s2idle | 未在仓库确认 | 未完成；只有部分 PMIC 初始化 | MAX77705 电池/充电/fuel gauge；suspend 已实现 | ❌ PMIC 不同；只有 gts 有完整电源实现 |

## 2. 逐项说明

### SoC / CPU / GPU

- 四台都是 SM8250 家族、ARM64、Adreno 650。**这是本项目最大的可复用基础**：CPU 启动、GIC、UFS 控制器、GPU 指令集/固件格式都同代。
- MRR 与 elish 是 **SM8250-AC**（Snapdragon 870），dby 是 SM8250（865），gts 是 865+ 平台。频率/电压表不同，ADT 里的 `cpu` 节点要按本机 `board.toml`/DTS 填。
- GPU 型号相同不等于驱动可直接用：gts 的 Adreno650 kext 需要换 MRR 的 GMU 固件、SMMU、电源域、时钟；但寄存器/IR3/Turnip 层可复用。

### UEFI

- MRR 的 UEFI 是 **edk2-msm（三星 r8q 底子）**改造，已能启动 Linux；它不是 Mu-Silicium，但提供标准 UEFI 服务（GOP/FAT/BlockIo）。
- dby 的 `uefi-dby_w09` 是 Mu-Silicium 的华为平台包；gts 也是 Mu-Silicium 风格。两者证明“华为/三星 SM8250 平板可以跑 UniXNU 固件”。
- elish 没有可刷 UEFI，**不能作为启动先例**。

### 内存 / 存储

- dby 6 GB 只显示 3 GB，说明 XNU 内存图仍保留了近一半；gts 6 GB 显示 6.7 GB（含压缩/统计差异）。MRR 8 GB 应在 ADT 中声明完整 DRAM，并保留 GPU/ADSP/TA 等 carveout。
- MRR 的 `preload` 1400 MiB 可放 dby 规模的 payload（约 208 MB）——`patch` 的 64 MiB ESP 只有 33.2 MiB 空闲，放不下 120 MiB 内核；但 iPadOS 根/Data 仍需要独立块设备。gts 用 `sda39`，dby 用 `userdata`；MRR 两者都不能直接照搬（见 `hardware/storage.md`）。

### 显示 / 触摸

- 四台面板都不同：MRR 是 OTM1901A 双 4-lane 60 Hz；elish 是双 3-lane 120 Hz；dby 是 2560×1600 120 Hz；gts 是 2800×1752 AMOLED。**面板初始化序列、DSI PHY 配置、背光控制不能互抄。**
- 触摸控制器四台四种：Goodix GT7382（I2C）、Novatek NT36523（SPI）、Novatek（SPI）、STM FTS（I2C）。**没有一台能直接给 MRR 提供触摸驱动代码**；只能复用 `ShengHidInput` 的 HID 发布接口。

### 音频 / 无线 / 电源

- 音频：四台都用 Q6 DSP/ADSP 框架，但功放不同（AW88262 / TFA9874 / CS35L41）。**DSP/APR/AFE 框架可复用，功放驱动必须重写。**
- 无线：MRR 与 gts 都是 QCA6390，这是四台里唯一“同模组”的字段，**复用优先级最高**。
- 电源：MRR 是 PM8150B，gts 是 MAX77705；dby 没有完整电源实现。**没有可直接复用的充电/休眠代码。**

## 3. 结论

| 结论 | 说明 |
| --- | --- |
| 可复用的“同” | SoC/CPU 架构、Adreno 650、QCA6390、UFS 控制器、Q6 DSP 框架、UEFI 标准服务 |
| 必须重写的“不同” | 面板/DSI/背光、GT7382 触摸、AW88262 音频、PM8150B 电源、分区布局 |
| 不能作为证据的“未知” | elish 的 UEFI/音频/无线；dby 的音频/网络/GPU；gts 的 MRR 面板/触摸/PMIC |

**一句话：MRR 与 gts 的“无线 + GPU”最像，与 dby 的“华为启动链”最像，与 elish 的“SoC”最像；没有任何一台是 MRR 的完整模板。**

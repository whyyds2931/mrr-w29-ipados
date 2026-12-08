# MRR-W29 iPadOS 可行性评估

- 研究日期：2026-11-28
- 方法：对九项能力逐项给“现有证据 / 参考项目 / 需完成工作 / 主要障碍 / 定性概率”。概率是**工程判断**，不是统计预测；无源码证据的标“未知”。
- 总证据：UniXNU 主仓及三设备仓 README/配置、MRR 本地文档、XNU/EDK2/Mesa 路径核验。

## 1. 九项评估

### 1.1 UEFI 启动

| 项 | 内容 |
| --- | --- |
| 现有证据 | MRR 已有 `SM8250_UEFI.fd` 7,340,032 B + BootShim，SimpleInit 可从 ESP 启动 Linux；GOP 1600×2560、UFS、按键均工作（`docs/uefi-line-standalone.md`） |
| 参考项目 | dby_w09 的 `uefi-dby_w09`（Mu-Silicium 华为平台）；gts 的 Mu-Silicium 平台 |
| 需完成 | 把 `UniXNUPkg`/`DarwinBoot`/`ArmDTPlatform` 加入现有 `mrr-w29.dsc/fdf.inc`，或让 SimpleInit 从 ESP 加载 `UniXNU.efi`；确认 `EFI_DTB_TABLE`、`LoadImage`、payload 读取 |
| 主要障碍 | FD 体积接近 6.11 MB 上限；SimpleInit 能否加载 DXE 驱动/EFI App 未验证；`AutoReturnDxe` 不能留空壳 |
| 定性概率 | **高（70–80%）**：MRR 已证明 UEFI 能启动 Linux，剩下是集成/体积问题，不是“有没有 UEFI” |

### 1.2 XNU 内核启动

| 项 | 内容 |
| --- | --- |
| 现有证据 | UniXNU 已在 SM8250 华为平板（dby_w09）启动 XNU 并进锁屏；同一 SoC 的 gts 也启动；MRR 有完整 DRAM/CPU/UFS 资料 |
| 参考项目 | dby_w09（华为启动链）、gts7xlwifi（SM8250 common/ADT） |
| 需完成 | MRR 的 ADT（CPU/GIC/UART/UFS/PMIC/panel/touch）、内存图、预链接内核、DarwinBoot 日志通道 |
| 主要障碍 | ADT 错一个 `reg` 就 panic；4K 页/内存 carveout；没有 MRR 的 `chip_id`/`board_id`；XNU 早期无 shell |
| 定性概率 | **中（50–60%）**：同 SoC 有成功先例，但 MRR 的板级描述要从零写 |

### 1.3 进入 iPadOS 用户空间

| 项 | 内容 |
| --- | --- |
| 现有证据 | dby_w09 已进 iPadOS 17.7.11 用户空间到锁屏；gts 已日常使用；说明 XNU + 用户空间在 SM8250 可行 |
| 参考项目 | dby_w09、gts7xlwifi |
| 需完成 | 独立 iPadOS 根卷（32 GB 从 userdata 切）、System/Data 卷、Data 种子（macOS）、TrustCache/owner data、launchd |
| 主要障碍 | **MRR 没有独立根卷**；userdata 缩容是全项目最高风险操作；Data 种子需要 macOS；分区方案未验证 |
| 定性概率 | **中低（30–40%）**：技术路径存在，但卡在分区/种子，不是驱动 |

### 1.4 显示锁屏

| 项 | 内容 |
| --- | --- |
| 现有证据 | MRR UEFI GOP 1600×2560 已亮；dby 用 GOP + CPU 渲染进锁屏；gts 用原生 GPU 扫描 |
| 参考项目 | dby_w09（GOP/CPU）、gts（GPU scanout） |
| 需完成 | `GopFramebuffer`/`NativeLegacyDisplay` 接入；显示旋转（原生竖屏）；背光固定亮度 |
| 主要障碍 | 原生竖屏 vs iPadOS 横屏 UI；双 DSI/背光；GPU 未移植时只能 CPU 渲染 |
| 定性概率 | **中（50–60%）**：GOP 已现成，dby 有先例；旋转/背光是变量 |

### 1.5 触摸屏可用

| 项 | 内容 |
| --- | --- |
| 现有证据 | MRR Linux GT7382 已工作：I2C13 0x5d、GPIO38 复位、GPIO39/irq257、10 点、120 Hz、帧格式已解析 |
| 参考项目 | dby 的 `ShengHidInput` 模型；gts 的 STM 触摸核心；**没有 Goodix XNU 驱动** |
| 需完成 | 新写 GT7382 I2C kext（上电/复位/固件/中断/帧解析/坐标变换），填 `native_touch_*`，由 `ShengHidInput` 发布 |
| 主要障碍 | 固件/校准来源；XNU I2C/GPIO/中断模型；旋转坐标 |
| 定性概率 | **中低（30–40%）**：硬件知识齐全，但驱动要从零写，固件是未知 |

### 1.6 GPU 硬件加速

| 项 | 内容 |
| --- | --- |
| 现有证据 | gts7xlwifi 已把 Adreno 650 + AdrenoMetal + Turnip 做到可用；MRR Linux GPU 670 MHz 稳定 |
| 参考项目 | gts7xlwifi（Adreno650 kext/AdrenoMetal）、Mesa Freedreno/Turnip |
| 需完成 | 移植 Adreno650 kext；换 MRR GMU 固件/SMMU/电源/时钟；接 IOSurface/scanout；交叉编译 Turnip |
| 主要障碍 | GPU hang/SoC reset；内存 carveout；固件版本；用户空间签名 |
| 定性概率 | **中（40–50%）**：同 GPU 有现成驱动，但板级改动多、调试成本高 |

### 1.7 音频播放/录音

| 项 | 内容 |
| --- | --- |
| 现有证据 | MRR Linux 四扬声器/麦克风已实测（AW88262 + Primary TDM 4 slot/32-bit/6.144 MHz）；gts 有 ADSP/APR/AFE 音频框架 |
| 参考项目 | gts7xlwifi（T970Audio/CS35L41）；MRR 本地音频文档（AW88262/TDM slot） |
| 需完成 | ADSP 启动/PAS、APR/QRTR、AFE/TDM、AW88262 四颗功放、扬声器/麦克风路由、校准/保护 |
| 主要障碍 | XNU 没有 QRTR/ASoC；AW88262 驱动要新写；功放固件/校准；四扬声器 slot 映射 |
| 定性概率 | **低到中（25–35%）**：播放可能先通，录音/校准更难 |

### 1.8 Wi-Fi / 蓝牙

| 项 | 内容 |
| --- | --- |
| 现有证据 | MRR 与 gts 都是 QCA6390；MRR Linux ath11k + BlueZ A2DP 已工作；gts 有 NativeWifi/BlueTool |
| 参考项目 | gts7xlwifi |
| 需完成 | PCIe 枚举、PMU 电源/GPIO、ath11k kext、固件/校准、iPadOS `wifid` 接口、蓝牙 UART/BlueTool |
| 主要障碍 | 固件/校准不能跨机；PCIe 链路；蓝牙 UART；iPadOS 网络服务 |
| 定性概率 | **中高（55–65%）**：四台里唯一同模组，复用度最高 |

### 1.9 休眠 / 唤醒 / 充电

| 项 | 内容 |
| --- | --- |
| 现有证据 | MRR Linux 只有 s2idle，deep sleep 未验证，镜像 mask suspend；充电 PM8150B 可用；gts 有 MAX77705 suspend/充电 |
| 参考项目 | gts7xlwifi（电源框架，但 PMIC 不同） |
| 需完成 | SPMI/PM8150B charger/fuel gauge、电源键/唤醒源、CPU idle、电源域、GPU/ADSP 投票、热管理 |
| 主要障碍 | **没有 deep sleep 成功先例**；SPMI 驱动缺失；电池安全；唤醒源 |
| 定性概率 | **低（20–30%）**：这是最可能“做不出来/做不稳”的一项 |

## 2. 总表

| 能力 | 概率 | 关键前提 |
| --- | --- | --- |
| UEFI 启动 | 高 70–80% | 现有固件 + UniXNU 模块集成 |
| XNU 启动 | 中 50–60% | ADT/内存图正确 |
| 用户空间 | 中低 30–40% | 独立根卷 + macOS 种子 |
| 锁屏 | 中 50–60% | GOP + 旋转/背光 |
| 触摸 | 中低 30–40% | 新写 GT7382 kext |
| GPU | 中 40–50% | 移植 Adreno650 kext |
| 音频 | 低中 25–35% | AW88262 + ADSP/APR |
| Wi-Fi/BT | 中高 55–65% | QCA6390 固件/校准 |
| 休眠/充电 | 低 20–30% | PM8150B + deep sleep |

## 3. 总体判断

- **“能启动 XNU / 能亮锁屏”**：有现实先例，概率中等；MRR 的 UEFI 是加分项。
- **“能触摸、能连 Wi-Fi”**：概率中等；触摸要新写驱动，Wi-Fi 复用度高。
- **“能日常使用（GPU/音频/休眠/充电都稳）”**：概率低到中低（**15–25%**），且瓶颈不在 SoC，而在分区、电源、板级驱动。
- **最大未知**：GT7382 固件/校准、AW88262 音频链路、PM8150B deep sleep、userdata 缩容。

## 4. 结论

技术上不是“不可能”，但也不是“刷个镜像就成”。**最合理的期望是：先做到锁屏 + 触摸 + Wi-Fi，GPU/音频/电源作为长期目标。** 如果目标是“日常主力机”，当前证据不足以支持乐观判断。

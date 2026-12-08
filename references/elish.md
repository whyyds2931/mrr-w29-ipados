# UniXNU-elish（小米平板 5 Pro，SM8250-AC）研究报告

- 实际仓库：`https://github.com/hpadmx/UniXNU-elish`
- 用户给的 URL：`https://github.com/UniXNU/UniXNU-elish`（404，不存在）
- 分支 / commit：`master` / `3481d725ffda7f147d1b4d3bb9dea5748f6126f8`
- 提交日期：2026-11-01
- 研究日期：2026-11-28
- 本地快照：WSL `~/ipados-research/repos/UniXNU-elish`
- 证据：README、`board.toml`、`porting.toml`、`Makefile`、`README.md` 原文；未编译。

## 1. 设备定位

- 设备：Xiaomi Pad 5 Pro（代号 `elish`）
- SoC：SM8250-AC（Snapdragon 870），与 MRR-W29 完全同型号
- 内存：6/8 GB
- 显示：双 CPhY DSI，每路 800×2560，合计 1600×2560，120 Hz，3-lane
- 触摸：Novatek NT36523，SPI（QUP）
- 背光：KTZ8866
- 存储：UFS，2-lane，QMP v4
- 引导：已解锁 bootloader

> UniXNU 设备页写的是“Pad 5 Pro Wi-Fi”，仓库 README 第 9 行写的是“5G（codename elish）”。蜂窝/Wi-Fi 版本未统一，**不影响 SoC 参考价值，但影响基带/无线结论**，标记为待确认。

## 2. 项目真实状态

README 说得很直白：

- 仓库只有移植脚手架和板级描述，**没有可刷的 UEFI 镜像**；
- 需要先完成 `elishPkg`（Mu-Silicium 平台包）才能产出 flashable image；
- 硬件 bring-up 主要在 Linux 侧做，XNU 侧还没有可验证的启动记录；
- `board.toml` 里 `chip_id`、`board_id`、`ramdisk`、`preload` 等字段仍有 `TODO`；
- 没有 GPU、音频、Wi-Fi/蓝牙、电源的可用实现记录。

因此，**elish 不能作为“SM8250-AC 已能启动 iPadOS”的证据**。它的价值是“同 SoC 的板级常量、面板/触摸/UFS 资料、以及设备仓库的标准骨架”。

## 3. 对 MRR-W29 可复用的内容

| 内容 | 复用方式 | 证据 |
| --- | --- | --- |
| SM8250-AC 的 CPU/GPU/内存控制器常量 | 可直接对照 `sm8250-common` / `board.toml` | 仓库 `board.toml`、`dts/` |
| 双 CPhY DSI 的面板描述方式 | MRR 也是双 DSI 4-lane，可参考 panel timing/ADT 写法 | README“Display”节 |
| Novatek SPI 触摸的 UEFI 驱动组织 | MRR 是 Goodix I2C，**不能直接复用**，只能参考 `ShengHidInput` 接入方式 | `components.toml` / `package/` |
| UFS 2-lane QMP v4 的参数 | MRR 的 UFS 控制器同平台，可参考 lane/gear 配置 | README“UFS”节 |
| 设备仓库目录规范 | MRR 新建设备仓库时照此组织 | `board.toml`、`porting.toml`、`feeds.toml` |

## 4. 不能复用的内容

- **没有 UEFI 固件**：elish 的 `elishPkg` 还没做出来，不能把它的 boot 镜像思路当成“已验证”。
- **触摸控制器不同**：NT36523（SPI）≠ GT7382（I2C）。
- **面板不同**：elish 是 800×2560×2、3-lane；MRR 是 OTM1901A、4-lane×2，timing/初始化序列完全不同。
- **音频/无线没有实现**：elish 仓库没有可用的 XNU 音频或 QCA6390 记录。
- **分区布局不同**：不能把 elish 的 `preload`/`userdata` 方案直接套到 MRR。

## 5. 对 MRR 的具体启示

1. **SoC 同型号不等于板级可复用。** MRR 的 UEFI 已经比 elish 走得远（现有 edk2-msm 固件能启动 Linux），所以 MRR 不应该退回 elish 的“从零做 elishPkg”路线。
2. **elish 的 `board.toml` 可以作为 MRR 设备仓库字段模板**：芯片 ID、板 ID、RAM disk、preload、panel、touch、UFS 字段逐项填 MRR 的实际值。
3. **elish 的双 DSI 3-lane 与 MRR 的 4-lane 不同**，ADT 里的 `data-lanes`、`clock-lanes`、DSI PHY 配置必须按 MRR 实测值写，不能抄。
4. **elish 没有 GPU 记录**，MRR 的 Adreno 650 参考应优先看 gts7xlwifi，而不是 elish。

## 6. 结论

elish 是“同 SoC 的对照样本”，不是“可运行的先例”。它对 MRR 的最大价值是**证明 SM8250-AC 的设备仓库可以按同一套 UniXNU 模型组织**，以及提供双 DSI/UFS 的板级字段写法；它不能证明 MRR 能启动，也不能提供触摸/音频/无线的可用代码。

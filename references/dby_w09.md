# UniXNU-dby_w09（华为 MatePad 11，SM8250）研究报告

- 实际仓库：`https://github.com/WQSQW/UniXNU-dby_w09`
- 用户给的 URL：`https://github.com/UniXNU/UniXNU-dby_w09`（404，不存在）
- 分支 / commit：`main` / `715814d07840c817317892d5a585f4a3e769e343`
- 提交日期：2026-11-09
- 研究日期：2026-11-28
- 本地快照：WSL `~/ipados-research/repos/UniXNU-dby_w09`
- 证据：README 全文、`board.toml`、`porting.toml`、`feeds.toml`、`package/` 目录、`docs/devices/dby-w09.md`（UniXNU 主仓）。

## 1. 为什么它是本项目最重要的先例

这是目前公开资料里**唯一一台华为平板跑到真正 iPadOS 17.7.11 锁屏、并且触摸可用**的 SM8250 设备。它证明了：

- 华为的 ABL / boot 分区 / preload 结构可以被 BootShim + UEFI 绕过；
- XNU 可以在华为 SM8250 平板上启动；
- iPadOS 用户空间可以进到锁屏；
- 触摸可以通过“板级 I2C/SPI 核心 + `ShengHidInput` 发布 HID”的方式工作。

它同时暴露了所有“只到锁屏”项目的共同短板：GPU 未移植、音频/网络/摄像头未开始。

## 2. 硬件与启动配置（仓库可确认）

| 项 | 值 |
| --- | --- |
| 设备 | Huawei MatePad 11（`dby_w09`） |
| SoC | SM8250（Snapdragon 865） |
| 内存 | 6 GB |
| 存储 | 128 GB UFS |
| 显示 | 2560×1600，60/90/120 Hz 面板；当前锁屏按 60 Hz |
| 触摸 | Novatek，SPI（`ShengNovatekTouch` + `QcomGeniSpi`） |
| 音频 | TFA9874（4 颗），**未开始** |
| 网络 | 未开始；`porting.toml` 明确“No network component is selected” |
| 摄像头 | 未开始 |
| 目标系统 | iPadOS 17.7.11，`xnu-10063.141.1`，Darwin 23.6.0 |
| UEFI | `uefi-dby_w09` @ `423e222159dfa159d788769554007455d34e6193`，Mu-Silicium `dby_w09Pkg` |
| 刷写 | `boot`（BootShim + UEFI FD）+ `preload`（208 MB payload）；`userdata` 承载 iPadOS 根/数据 |
| 启动时间 | 约 18–25 秒到锁屏（仓库记录） |

## 3. 启动链实际路径

```text
华为 ABL
  └─ boot 分区: Android boot header → BootShim → UEFI FD
       └─ Mu-Silicium dby_w09Pkg: PrePi → DXE → BDS
            └─ UniXNUDxe → UniXNU.efi
                 ├─ 读 unixnu.toml
                 ├─ 从 preload 读 payload（208 MB）
                 ├─ 生成 ADT（dby_w09 的 DTS + 板级参数）
                 └─ DarwinBoot 跳 XNU
                      └─ XNU → 根卷（userdata）→ launchd → SpringBoard → 锁屏
```

关键细节（README 原文）：

- `boot` 与 `preload` 是新增/改写的分区，**不动原厂 `system`/`vendor`**；
- `userdata` 被复用为 iPadOS 根卷，仓库说“不再需要重建 userdata 分区”（某个版本之后）；
- 首次启动需要 macOS 侧做 Data 卷种子；Windows/Linux 不能完成全流程；
- 启动日志通过 UART/USB CDC；没有 host 可见日志时每次迭代都要“刷机 + 拍照”。

## 4. 已实现 / 未实现（按 README 与 porting.toml）

### 已实现

- ✅ UEFI 启动、XNU 启动、iPadOS 17.7.11 用户空间、锁屏；
- ✅ 触摸：Novatek 面板核心把触点填入 `native_touch_*`，`ShengHidInput` 发布为 HID；
- ✅ 显示：GOP 帧缓冲 + `GopFramebuffer`/`NativeLegacyDisplay`，CPU 渲染锁屏；
- ✅ UFS：`ShengUfs`（SM8250 stream）；
- ✅ CPU 多核/簇：`ArmCpu` 分支 + `native-smp-*` patch；
- ✅ 基础按键/电源键、部分 PMIC 初始化。

### 未实现 / 明确失败

- ❌ GPU：Adreno 650 未移植；锁屏是 CPU 渲染，颜色条/花屏是已知现象；
- ❌ 音频：TFA9874 未开始；`porting.toml` 没有音频组件；
- ❌ Wi-Fi / 蓝牙：没有选择网络组件；`sheng-disable-jobs` 直接禁用 `identityservicesd`、`locationd`、`CommCenter`、`bluetoothd`；
- ❌ 摄像头；
- ❌ 原生 USB / 外设；
- ❌ 休眠/唤醒、充电管理没有可用记录；
- ❌ 3 GB 可用内存（6 GB 机型），内存图仍不完整。

## 5. 对 MRR-W29 的可复用部分

| 内容 | 复用判断 | 说明 |
| --- | --- | --- |
| 华为 boot/preload 双分区思路 | **高** | MRR 有 `patch` 256 MiB 可扮演 `preload`；`boot` 96 MiB 可放 BootShim+FD |
| Mu-Silicium `dby_w09Pkg` 的华为平台初始化 | **中** | MRR 是 MatePad Pro 10.8，PMIC/面板/按键不同，需要新 platform package；但 ABL 交互、UEFI 内存图、UFS 初始化可参考 |
| `ShengHidInput` HID 发布模型 | **高（框架）** | MRR 的 GT7382 可以复用“板级核心填 `native_touch_*` → ShengHidInput 发布”的接口，但要新写 GT7382 核心 |
| `ShengNovatekTouch` | **低** | 控制器不同（Novatek SPI vs Goodix I2C），不能直接搬 |
| `ShengUfs` SM8250 stream | **高** | MRR 同为 SM8250 UFS 控制器；dby 钉的 `NativeUfs-alioth@ab54059` 可参考 |
| `ArmCpu` 簇类型/多核 patch | **高** | MRR 是 4+3+1 簇，dby 的 `native-smp-type-clusters` 思路可直接用 |
| `GopFramebuffer` + CPU 渲染 | **高** | MRR 现有 UEFI GOP 1600×2560，可先走同样的“CPU 渲染锁屏”路径 |
| 音频/网络/GPU 代码 | **无** | dby 没有实现，不能作为参考 |

## 6. 对 MRR 的关键警告

1. **“dby_w09 能跑”不等于“MRR 能跑”。** dby 的触摸是 Novatek SPI，MRR 是 Goodix I2C；dby 的面板是 2560×1600 普通面板，MRR 是 OTM1901A 双 DSI；dby 的音频是 TFA9874，MRR 是 AW88262。
2. **dby 把 `userdata` 直接给 iPadOS 用。** MRR 的 `userdata` 里有 Arch 的 16 GiB 根镜像，不能照做；必须另做分区方案（见 `hardware/storage.md`）。
3. **dby 没有 GPU。** 如果目标是“可交互桌面”，不能把 dby 当成完整样板；GPU 要看 gts7xlwifi。
4. **dby 的 UEFI 是 Mu-Silicium 平台包。** MRR 已有 edk2-msm 的 UEFI，先评估“把 UniXNU 模块挂进现有固件”是否比“移植 Mu-Silicium 平台”更省事。

## 7. 结论

dby_w09 是“华为 SM8250 + 真 iPadOS 锁屏 + 触摸”的唯一公开证据，也是 MRR 启动链和 HID 模型的最佳参考。但它只证明了“能亮、能摸”，没有证明“能日常用”。MRR 应把它当作**第一阶段目标（锁屏 + 触摸）的模板**，而不是最终形态的模板。

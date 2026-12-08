# MRR-W29 显示（DSI / 面板 / 背光）适配研究

- 研究日期：2026-11-28
- 证据：`H:\matepad-linux\docs\display-panel-otm1901a-verified.md`、`docs/mrr-config-snapshot-20261127.md`、`docs/uefi-line-standalone.md`、设备树 `sm8250-huawei-mrr-w29-common.dtsi`。

## 1. 硬件事实

| 项 | 值 | 证据 |
| --- | --- | --- |
| 面板 | AUO **OTM1901A** | DTS `compatible = "auo,otm1901a-mrr-w29"`（第 868 行） |
| 尺寸 | 10.8" | 设备规格 |
| 分辨率 | **1600×2560（原生竖屏）** | DTS/面板文档；物理旋转后横屏 2560×1600 |
| 接口 | **双 DSI，每路 4 lane** | 面板文档 |
| 像素格式 | RGB888 | 面板文档 |
| 刷新率 | **60 Hz（面板只有这一个模式）** | `resize-lag-diagnosis-20261127.md` §293 |
| 背光 | **RT8555×2，I2C 0x31** | `display-panel-otm1901a-verified.md` |
| UEFI GOP | **1600×2560，stride 6400，基址 0x9C000000** | `uefi-line-standalone.md` |

## 2. Linux 侧已有什么

- 原生 DRM 面板驱动 `otm1901a` 已工作，KDE/Wayland 能显示；
- 背光与面板生命周期已解耦（v26 修复），背光可独立调；
- DSI 双链路、4 lane、RGB888 时序已实测；
- 面板原生竖屏，Linux 用旋转/合成器处理，硬件本身不旋转。

## 3. XNU 侧的三种显示路径

| 路径 | 做法 | 参考 | 风险 |
| --- | --- | --- | --- |
| **A. GOP 继承 + CPU 渲染** | UEFI 初始化面板，XNU 直接把 GOP 帧缓冲当 scanout，SpringBoard 用 CPU 画锁屏 | dby_w09；`GopFramebuffer` + `NativeLegacyDisplay` | 性能低、不能跑 GPU 合成；但最容易先亮 |
| **B. 原生 DSI 面板驱动** | XNU kext 自己初始化 OTM1901A、DSI PHY、背光，拿自己的 scanout | gts7xlwifi（AMOLED 双 DSI） | 需要面板初始化序列、DSI PHY、时钟/电源；工作量大 |
| **C. GPU scanout** | Adreno650 渲染到 IOSurface，显示 kext 扫出 | gts7xlwifi | 依赖 GPU kext；最后做 |

**建议顺序：A → B → C。** 先用 GOP 把锁屏点亮，证明 XNU 用户空间能跑；再决定是否值得写原生面板驱动。

## 4. MRR 特有的三个坑

### 4.1 原生竖屏 vs iPadOS 横屏 UI

- GOP 是 1600×2560（竖屏）；iPadOS 的 SpringBoard 默认按设备方向布局。
- UniXNU 的 ADT 有 `display-rotation` 参数（`adt.chosen.u32`，参考 `docs/devices/piano-donyanchen.md` §314）；`rotate` 在 boot configuration 里是“空闲高亮旋转”，不是 UI 旋转。
- 真正让 UI 转横屏需要 **sensor HID（加速度计/方向服务）**，gts 用 `t970-sensors=112` + 假重力让 `locationd` 转屏；MRR 的自动旋转在 Linux 下依赖 fastrpc/传感器，XNU 侧还没有 `NativeHidInput` 传感器实现。
- 结论：**先接受竖屏锁屏**，或把 `display-rotation=90` 写进 ADT 试；不要一开始就追求自动旋转。

### 4.2 背光不在面板驱动里

- Linux 已经把背光独立成 RT8555（I2C 0x31）；XNU 没有 I2C 背光驱动。
- 第一阶段可以让 UEFI 把背光开到一个固定亮度，XNU 不做调光；第二阶段再写 I2C 背光 kext。
- 注意 MRR 有 **两颗 RT8555**（左右背光），只写一颗会出现半边暗。

### 4.3 DSI 双链路

- MRR 是双 DSI 各 4 lane；如果只初始化一条链路，画面会只亮一半或黑屏。
- Linux 面板驱动已经处理了双链路；XNU 若走原生 DSI，必须把两条 PHY/两个 DSI controller 都配对。

## 5. 验收判据

| 阶段 | 判据 |
| --- | --- |
| GOP 锁屏 | UEFI 菜单后能看到 Apple  logo/锁屏；`frame` 不是全黑；分辨率 1600×2560 |
| 背光 | 固定亮度可读；两颗 RT8555 都亮 |
| 原生 DSI | 面板初始化后无花屏/撕裂；60 Hz 稳定 |
| GPU scanout | 能显示一个 GPU 渲染的 clear/三角形，无 hang |

## 6. 结论

显示是 MRR 最有希望先出成果的子系统：**UEFI 已经把面板点亮，GOP 帧缓冲现成**。第一阶段不要写原生 DSI 驱动，直接用 GOP 继承 + CPU 渲染锁屏；把“原生面板/背光/GPU scanout”留到锁屏之后。

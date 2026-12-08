# MRR-W29 触摸（Goodix GT7382）适配研究

- 研究日期：2026-11-28
- 证据：`H:\matepad-linux\docs\mrr-config-snapshot-20261127.md`、`docs\huawei-opensource-mrr-w29.md`、`docs\i2c-touch-bus-400k-20261126.md`、`H:\matepad-linux\.scratch\touch-rate\driver\`（`mrr_gt7382.c`、`gt7382-frame.h`）。

## 1. 硬件事实

| 项 | 值 |
| --- | --- |
| 控制器 | **Goodix GT7382**（GTX8 系列） |
| 总线 | I2C13（`/soc@0/geniqup@ac0000/i2c@a94000`），**400 kHz** |
| 地址 | **0x5d**（7-bit） |
| 中断 | GPIO39 → virq **257**，边沿触发，纯中断（无轮询） |
| 复位 | **GPIO38** |
| 供电 | **PM8150 L13，3.008 V**（触摸 VCC） |
| 采样 | 控制器上限 **120 Hz**；Linux 实测 p50 8.34 ms |
| 触点 | **10 点**（`MRR_TOUCH_MAX 10`） |
| 坐标 | 原始 `x ≤ 1599`、`y ≤ 2559`（竖屏） |
| 帧格式 | `3 + 8×n` 字节；每点 `id, x(2), y(2), width(2)`（`gt7382-frame.h`） |
| 驱动状态 | Linux 已工作：`event3`/`event4`，KDE 触摸正常 |

## 2. Linux 侧已经证明的事

- I2C 地址 0x5d 可读，固件/坐标帧可解析；
- 10 点、120 Hz、坐标范围 1600×2560；
- 纯中断模式稳定（GPIO39/irq257），无 I2C timeout；
- 复位 GPIO38、供电 L13 的时序已在驱动/文档中出现。

**这些是 XNU 驱动最宝贵的“寄存器/时序金标准”。**

## 3. UniXNU 现有触摸模型

UniXNU 没有 Goodix 驱动。它的通用模型是：

```text
板级触摸核心（I2C/SPI 读寄存器，解析触点）
  └─ 填 native_touch_* 全局/回调
       └─ ShengHidInput（发布 IOHIDDevice，供 backboardd/SpringBoard 使用）
```

- dby_w09：`ShengNovatekTouch`（Novatek SPI）填 `native_touch_*`；
- gts7xlwifi：STM FTS 核心（I2C5）填同样的接口；
- **MRR 需要新写一个 GT7382 核心**：上电（L13）→ 复位 GPIO38 → 读 ID/固件 → 配置 10 点/120 Hz → 中断处理 → 解析帧 → 填 `native_touch_*`。

## 4. 工作量与难点

| 工作 | 难度 | 说明 |
| --- | --- | --- |
| I2C 读写/复位/上电 | 中 | Linux 驱动已有完整序列，可照抄寄存器值 |
| 固件/校准 | **高** | GTX8 通常需要固件/校准数据；Linux 驱动是否加载了固件、从哪来，需要查清 |
| 中断 | 中 | XNU 的 GPIO→IRQ 映射（GPIO39/257）要在 ADT 里正确描述 |
| 坐标变换 | 中 | 原生竖屏 1600×2560；UI 横屏时要 `x/y` 交换/镜像 |
| HID 发布 | 低 | 复用 `ShengHidInput` 接口 |
| 多点/压感 | 中 | 10 点坐标已有；压感/宽度是否上报要确认 |

**最大风险不是 I2C，而是固件/校准。** 如果 GT7382 需要从厂商固件加载校准，而 Linux 驱动是靠内核内置表/一次性校准，XNU 侧必须先解决“固件从哪来、放哪里、怎么签名”。

## 5. 两条可选路径

### 路径 A：原生 GT7382 kext（推荐）

- 新写 XNU kext：I2C + GPIO + 中断 + 帧解析；
- 填 `native_touch_*`，由 `ShengHidInput` 发布；
- 优点：性能/多点/压感完整；缺点：工作量大，固件问题要先解决。

### 路径 B：USB/蓝牙触摸兜底（不现实）

- 外接 USB 触摸屏/鼠标可以验证“HID 输入路径”，但不能让平板本身可触控；
- 只能作为调试手段，不是产品方案。

## 6. 验收判据

1. `ShengHidInput` 日志出现 GT7382 设备；
2. 单指点击能移动光标/点按；
3. 10 点同时按下，坐标不串；
4. 120 Hz 帧率下无丢帧；
5. 旋转后坐标仍正确（或明确记录“仅竖屏”）。

## 7. 结论

触摸是 MRR 第二个必须自写的板级驱动（第一个是音频功放）。**Linux 侧已经把 I2C 地址、复位、坐标格式、10 点、120 Hz 全部验证清楚，XNU 侧不是“从零逆向”，而是“把已知序列写成 kext + 解决固件来源”。** 工作量中等偏高，但没有不可逾越的架构障碍。

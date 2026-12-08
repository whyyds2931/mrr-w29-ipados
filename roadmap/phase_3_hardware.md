# 阶段 3：硬件 bring-up（锁屏、触摸、无线、GPU）

- 前置：阶段 2 的 B2 稳定；已有 `boot`/`patch` 回滚。
- 目标：进入 iPadOS 用户空间，点亮锁屏，触摸可用，Wi-Fi/蓝牙可用；GPU 作为本阶段后段目标。
- 本阶段开始触碰 `userdata`（P3.0），这是全项目最高风险步骤，必须先完成备份与回滚演练。

## P3.0 根卷与用户空间（高风险，先决条件）

1. **备份**：`userdata` 元数据 + Arch 16 GiB 根镜像 + GPT；校验 `C:\mrr-backup`。
2. **离线缩容**：在 U-Boot/initramfs 里，userdata 未挂载时，用 F2FS `F2FS_IOC_RESIZE_FS` 从尾部切 32 GB；
   - 不用 UniXNU `dual_sys` 原版（它假设 TWRP/ADB）；
   - 先在测试镜像/小分区演练；
   - 记录块数/UUID/分区号。
3. **新建 `unixnu` 分区**：32 GB，放 iPadOS System/Data。
4. **Data 种子**：macOS 上用合法 IPSW 生成 owner data；写入 Data 卷。
5. **首次启动**：XNU 挂 System/Data，launchd 启动；目标看到锁屏（哪怕 CPU 渲染）。

**验收：** iPadOS 锁屏出现；能回到 Linux（recovery）；分区可回滚。

**失败即停：** 缩容失败/分区异常/无法回 Linux → 停止硬件阶段，先恢复。

## P3.1 显示锁屏（GOP）

- `GopFramebuffer`/`NativeLegacyDisplay` 接入；
- 1600×2560、stride 6400；先竖屏，`display-rotation` 试 90；
- 背光固定亮度（UEFI 开好），XNU 不做调光；
- 判据：锁屏可见、不黑、不花屏；CPU 渲染可接受。

## P3.2 触摸（GT7382）

- 新写 GT7382 I2C kext：L13 上电、GPIO38 复位、GPIO39/irq257、10 点帧解析；
- 填 `native_touch_*`，`ShengHidInput` 发布；
- 判据：单指点击有效；10 点不串；旋转后坐标正确（或明确仅竖屏）。

## P3.3 Wi-Fi / 蓝牙（QCA6390）

- PCIe 枚举 → PMU 电源/GPIO → ath11k kext → MRR 固件/校准；
- 蓝牙 UART/BlueTool；
- 判据：扫描到 SSID、连接 WPA2、拿到 IP；蓝牙能配对/A2DP。

## P3.4 GPU（Adreno 650）

- 移植 gts Adreno650 kext；换 MRR GMU 固件/SMMU/电源/时钟/内存 carveout；
- AdrenoMetal + Turnip 用户空间；
- 判据：`MTLDevice` 创建成功；clear/三角形能显示；无 GPU hang。

## P3.5 音频（可后移到 P4）

- ADSP/PAS → APR/QRTR → AFE/TDM → AW88262 四颗；
- 判据：四扬声器出声；麦克风能录；不损坏扬声器。

## 1. 阶段顺序

```text
P3.0 根卷（最高风险）
  └─ P3.1 GOP 锁屏
       ├─ P3.2 触摸
       ├─ P3.3 Wi-Fi/蓝牙
       └─ P3.4 GPU
            └─ P3.5 音频（可后移）
```

**不要并行 P3.0 和 P3.2**：根卷没稳定前，触摸驱动没有用户空间可验证。

## 2. 验收总表

| 项 | 判据 | 失败处理 |
| --- | --- | --- |
| 根卷 | 锁屏出现；可回 Linux | 停止，恢复分区 |
| 显示 | 1600×2560 锁屏可见 | 回 GOP/背光/旋转 |
| 触摸 | 单指/10 点/坐标 | 回固件/中断/坐标 |
| Wi-Fi | 扫描/连接/IP | 回 PCIe/固件/校准 |
| 蓝牙 | 配对/A2DP | 回 UART/固件 |
| GPU | MTLDevice/clear/无 hang | 回固件/内存/电源 |

## 3. 主要风险

- P3.0 失败可能丢 Arch 数据（见 `feasibility/risk_assessment.md` R1）；
- 触摸固件/校准缺失（R6）；
- GPU hang/SoC reset（R8）；
- Wi-Fi 校准跨机（R10）。

## 4. 退出条件

- [ ] 锁屏稳定出现；
- [ ] 触摸可用；
- [ ] Wi-Fi 可用（至少扫描/连接）；
- [ ] 能回 Linux；
- [ ] GPU 至少“kext 加载不 hang”（完整加速可留 P4）。

## 5. 结论

阶段 3 是“从能启动到能交互”的门槛。**P3.0 根卷是全项目最危险的一步；在它成功之前，不要写触摸/GPU 的“完成”结论。** 先锁屏、再触摸、再无线、最后 GPU/音频。

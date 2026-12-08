# MRR-W29 音频（AW88262 + Q6 ADSP）适配研究

- 研究日期：2026-11-28
- 证据：`H:\matepad-linux\docs\audio-v102-final-config.md`、`audio-dual-sync6-primary-result.md`、`audio-original-source-and-speaker-history.md`、`audio-mic-status.md`；设备树 `sm8250-huawei-mrr-w29-common.dtsi` 第 679–733 行。

## 1. 硬件事实

| 项 | 值 |
| --- | --- |
| 功放 | **4× AW88262**（兼容节点写 `awinic,aw88261`），I2C **0x30 / 0x31 / 0x32 / 0x33** |
| 功放固件 | `awinic/aw88230_2113_mrr-w29.bin` |
| DSP | Qualcomm **Q6 ADSP**，通过 QRTR/APR 与 Linux 通信 |
| 接口 | **Primary TDM**，4 slot，32-bit，**6.144 MHz**，RX mask `0x0f` |
| 通道映射 | 0x30/0x32 左路 slot0；0x31/0x33 右路 slot3（实测） |
| 扬声器 | 四扬声器，左右/上下布局；方向依赖横屏/竖屏 |
| 麦克风 | 已有录音路径（`audio-mic-status.md`），但与扬声器路径独立 |
| Linux 状态 | 扬声器、麦克风、蓝牙 A2DP 均已实测；v102 配置为当前基线 |

## 2. Linux 侧已经踩过的坑（XNU 会重复遇到）

1. **TDM 不是 tertiary，是 primary**：厂商 DTS 写的是 primary TDM；早期用错 TDM 导致四颗功放不响。
2. **slot 映射不是“填 AUX0/1 就够”**：0x31/0x33 需要 slot3；只填 AUX0/1 会漏掉右路。
3. **slot 数/位宽/时钟**：4 slot、32-bit、6.144 MHz；主线默认 8 slot 会不匹配。
4. **功放 INIT_CHIP 顺序**：四颗都要 start success；I2C 地址/CHSEL 要对应。
5. **QRTR 死锁**：Linux 侧 QRTR TX 死锁需整机重启清；XNU 侧如果照搬 QRTR 也要面对。
6. **扬声器/麦克风路径不能混**：不要把播放链路的配置套到录音；两者 AFE 端点不同。

## 3. UniXNU 现有音频模型（gts7xlwifi）

gts 的 `T970Audio` 是：

```text
XNU 音频 kext
  ├─ ADSP 启动（PAS）
  ├─ APR/QRTR 端点
  ├─ AFE（TDM/I2S 配置）
  ├─ CS35L41×4（I2C6）功放初始化
  └─ 扬声器/麦克风路由、校准
```

MRR 需要把“CS35L41”换成“AW88262”，把 TDM 配置换成 primary/4 slot/32-bit/6.144 MHz，把 I2C 地址换成 0x30–0x33，其余 ADSP/APR/AFE 框架可参考。

## 4. 工作量拆解

| 工作 | 难度 | 说明 |
| --- | --- | --- |
| ADSP 启动/PAS | 高 | 需要 ADSP 固件、内存 carveout、PAS 邮箱；Linux 已跑通 |
| APR/QRTR 端点 | 高 | XNU 没有 QRTR 栈；需要自己写或移植 |
| AFE/TDM 配置 | 中高 | 4 slot/32-bit/6.144 MHz；寄存器序列可从 Linux 抄 |
| AW88262 初始化 | 中 | I2C 寄存器/固件加载；Linux 驱动可参考 |
| 四扬声器路由 | 中 | slot/channel/方向映射；Linux 已实测 |
| 麦克风 | 中高 | 独立 AFE 端点/增益/回声参考；Linux 已有路径 |
| 校准/保护 | 高 | 扬声器阻抗/温度/限幅；厂商算法不在公开代码里 |

## 5. 主要风险

1. **ADSP 固件/内存图**：XNU 的内存保留区要与 ADSP carveout 对齐；错了会 panic 或 DSP 不启动。
2. **QRTR/APR 缺失**：gts 的音频实现依赖它；MRR 若没有对等栈，音频只能停在“功放上电但没数据”。
3. **功放固件来源**：`aw88230_2113_mrr-w29.bin` 在 Linux 根文件系统里；XNU 侧要把它放进 payload/ESP，并确保加载路径。
4. **四颗功放的 I2C 地址冲突/上电顺序**：Linux 已踩过；XNU 要按同样顺序。
5. **扬声器保护**：没有厂商校准，长时间大音量可能损坏；第一版应限制增益。

## 6. 分阶段验收

| 阶段 | 目标 | 判据 |
| --- | --- | --- |
| A0 | ADSP 启动 | XNU 日志出现 ADSP ready / APR 端点 |
| A1 | 功放上电 | 四颗 AW88262 ID 可读，I2C 无 NAK |
| A2 | TDM 出数据 | AFE 配置成功，TDM 有 clock/frame |
| A3 | 播放 | 播放一个 48 kHz 测试音，四扬声器都有声 |
| A4 | 录音 | 麦克风能录到环境声，不是全零 |
| A5 | 路由 | 横屏/竖屏声道正确，蓝牙 A2DP 不冲突 |

## 7. 结论

音频是 MRR 最复杂的子系统之一：**DSP/APR/TDM 框架可参考 gts，但 AW88262 功放、slot 映射、四扬声器/麦克风路由必须按 MRR 本地成果重写。** 它应排在“锁屏 + 触摸 + Wi-Fi”之后，不要在第一阶段碰。

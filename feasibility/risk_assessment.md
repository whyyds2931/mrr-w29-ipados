# MRR-W29 iPadOS 移植风险清单

- 研究日期：2026-11-28
- 评级：概率（低/中/高）× 影响（低/中/高/灾难）。用于决定“先做什么、什么不能做”。

## 1. 高风险（可能毁数据/毁设备）

### R1. userdata 缩容失败导致 Arch 根镜像丢失

- 概率：**中高**；影响：**灾难**（16 GiB Arch 根镜像 + 所有用户数据）。
- 触发：直接运行 UniXNU `dual_sys` 脚本；在线缩 F2FS；未备份；断电。
- 缓解：
  - 先做完整 `C:\mrr-backup` 校验；
  - 在 U-Boot/initramfs 离线环境做；
  - 先在小容量测试分区演练；
  - 保留原始 GPT/分区备份；
  - 任何 `fastboot flash userdata` 前必须二次确认。
- 早期预警：`fsck.f2fs` 报错、`F2FS_IOC_RESIZE_FS` 返回非 0、块数不一致。

### R2. 刷错分区/刷入别机镜像导致设备变砖

- 概率：中；影响：灾难（需 EDL/售后）。
- 触发：把 elish/dby/gts 的 boot/preload 刷进 MRR；改 `vbmeta`/GPT；刷 `super`。
- 缓解：
  - **本阶段禁止任何刷写**；
  - 后续刷写只碰 `boot`/`patch`（按 `docs/restore-procedure.md`）；
  - 不刷 `vbmeta`/`super`/`metadata`/`userdata`；
  - 每次刷前记录分区表/哈希。
- 早期预警：fastboot 报 `FAILED (remote: ...)`、设备进 EDL、黑屏。

### R3. 电池/充电安全

- 概率：中；影响：高（电池损坏/起火风险）。
- 触发：错误的 PM8150B 充电参数；无热保护；长时间大电流。
- 缓解：第一版只做“保守充电 + 温度监控”；不做快充；不绕过厂商保护；异常立即断电。
- 早期预警：电池温度异常、充电电流超限、鼓包。

## 2. 中高风险（卡住进度）

### R4. UEFI 体积超限 / SimpleInit 不能加载 UniXNU

- 概率：**中高**；影响：高（启动链走不通）。
- 证据：MRR FD 7,340,032 B，gzip 约 6.0 MB，已接近 6.11 MB；SimpleInit 的 `uefi-bootmenu` 能力未验证。
- 缓解：
  - 先做“ESP 里放 `UniXNU.efi`，SimpleInit 直接 StartImage”的最小实验；
  - 裁剪 SimpleInit 主题/字体/无用驱动；
  - 准备路线 B（Mu-Silicium `mrr-w29Pkg`）作为后备。
- 早期预警：pack 时 kernel > 6,110,000；UEFI 菜单看不到项；StartImage 返回错误。

### R5. ADT/内存图错误导致 XNU 早期 panic

- 概率：**高**；影响：高（无法启动）。
- 触发：`reg`/`interrupts`/`memory` 节点错；GPU/ADSP carveout 冲突；4K 页假设错。
- 缓解：先用最小 ADT（CPU/GIC/UART/内存）启动；逐节点加；每次只改一个变量；保留 UART 日志。
- 早期预警：`start.s` 后无日志、`PE_arm_init` panic、`Unable to find driver`。

### R6. GT7382 触摸固件/校准缺失

- 概率：**中高**；影响：中高（触摸不可用）。
- 证据：Linux 驱动已工作，但固件/校准来源未在文档中明确；XNU 没有 Goodix 驱动。
- 缓解：
  - 先查 Linux 驱动是否加载固件、从哪个路径；
  - 从本机 rootfs/厂商包提取固件；
  - 若固件不可得，先用“基础坐标模式”（如果 IC 支持）。
- 早期预警：I2C 读到 ID 但无触点；中断不来；坐标全 0。

### R7. 音频 QRTR/APR 缺失

- 概率：高；影响：中（无音频）。
- 证据：gts 的音频依赖 ADSP/APR；XNU 没有 QRTR 栈；MRR Linux 有 QRTR 死锁历史。
- 缓解：先做 ADSP 启动/APR 端点最小验证；音频放最后；不把“能出声”作为早期目标。
- 早期预警：ADSP 不 ready、APR 超时、TDM 无 clock。

### R8. GPU hang / SoC reset

- 概率：中高；影响：高（系统不稳定）。
- 证据：gts 文档提到 UI rotation re-layout 会 reset SoC；MRR 内存/电源不同。
- 缓解：先移植 kext 到“加载不 hang”；再做 clear；每次只改一个电源/内存参数；保留串口日志。
- 早期预警：GPU fault、GBIF halt、屏幕花屏、设备重启。

### R9. 电源 deep sleep 做不出来

- 概率：**高**；影响：高（无法日常）。
- 证据：MRR Linux 只有 s2idle，deep sleep 未验证；XNU 没有 PM8150B SPMI 驱动。
- 缓解：先做“电源键 + 电池信息 + 保守充电”；suspend 作为独立长期任务；不承诺“休眠可用”。
- 早期预警：suspend 后不醒、唤醒源丢失、电流不降。

## 3. 中低风险（可管理）

### R10. Wi-Fi/蓝牙固件/校准跨机

- 概率：中；影响：中。
- 缓解：只用 MRR 本机的 `board-2.bin`/固件；不拿 gts 的；先扫描后连接。
- 早期预警：PCIe 枚举到但固件加载失败；扫描为空；MAC 地址异常。

### R11. iPadOS 合法来源/签名

- 概率：中；影响：高（法律/安全）。
- 缓解：只用 Apple 官方 IPSW；不下载“修改版”；不分布；Data 种子在 macOS 做；遵守 Apple 许可。
- 早期预警：来源不明的 IPSW/工具；要求关闭 SIP/AMFI 的“一键脚本”。

### R12. 时间/精力低估

- 概率：高；影响：中。
- 证据：dby 只到锁屏就用了大量迭代；gts 是长期项目。
- 缓解：按阶段验收；不并行；每个阶段有“可回滚”的停止点。

## 4. 风险矩阵

| 风险 | 概率 | 影响 | 优先级 |
| --- | --- | --- | --- |
| userdata 缩容失败 | 中高 | 灾难 | **最高** |
| 刷错分区/别机镜像 | 中 | 灾难 | **最高** |
| 电池安全 | 中 | 高 | **最高** |
| UEFI 体积/加载 | 中高 | 高 | 高 |
| ADT/内存图 | 高 | 高 | 高 |
| 触摸固件 | 中高 | 中高 | 高 |
| GPU hang | 中高 | 高 | 高 |
| 音频 QRTR | 高 | 中 | 中高 |
| deep sleep | 高 | 高 | 高 |
| Wi-Fi 校准 | 中 | 中 | 中 |
| 法律/签名 | 中 | 高 | 高 |

## 5. 红线（不可越过）

1. 本阶段不刷任何分区、不改 GPT/启动链/内核/DTB/UEFI。
2. 不把别机镜像刷进 MRR。
3. 不在线缩 userdata；不在未备份时动分区。
4. 不使用未授权 iPadOS 固件。
5. 不在没有 UART/日志通道时盲试 XNU。
6. 不把“dby 能跑”当成“MRR 能跑”。

## 6. 结论

**这个项目的最大风险不是技术，而是“顺序错了”：先切分区/先刷机/先上 GPU，都会把可逆的研究变成不可逆的损坏。** 正确顺序是：UEFI 集成 → XNU 日志 → 锁屏 → 触摸/Wi-Fi → GPU/音频 → 分区/电源。每步都可回滚，才有资格谈“日常使用”。

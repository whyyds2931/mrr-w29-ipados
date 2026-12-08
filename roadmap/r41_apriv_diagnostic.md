# r41 APRIV 回读诊断候选

日期：2026-12-05

## 参考边界

本轮对照了 `UniXNU-pipa`、`UniXNU-gts7xlwifi`、`UniXNU-umi`、`UniXNU-cas` 和 `UniXNU-sheng`。Pipa 与 MRR 同为 SM8250/Adreno 650，确认 A650 的 `CP_APRIV_CNTL` 是 GPU 计算写回的必要条件；GTS 提供旧版完整 Metal 栈和缓存/BO 处理经验；Umi、Cas 只作为启动和 CPU presentation 对照；Sheng 只提供通用 Metal/Turnip 组织方式。没有复制其他设备的电源、面板、SMMU 地址或固件。

## r41 改动

只在 MRR `package/GpuProbe.cpp` 的 UCHE 状态行加入硬件回读：

- `0x844`：`CP_APRIV_CNTL`
- `0x842`：`CP_ADDR_MODE_CNTL`
- `0xE01`、`0xE19`：UCHE mode/client PF
- 保留原有 UCHE/UBWC/缓存状态

这样可以区分“写入了 APRIV”与“初始化后 APRIV 仍有效”，也能观察后续 Turnip 提交是否覆盖它。触摸、背光、菜单按键、MRR Linux 派生电源/SMMU/固件和显示配置均未改动。

## 构建与审计

- 内核 SHA256：`a881041d645ea012ac058fdc7e9f69e988ff353323dd7af4ffcbaa7393851441`
- 产物：`H:\\matepad-linux\\out\\ipados-r1\\payload-mrr-w29-a650-metal-global32-r41-diag.img`
- 镜像 SHA256：`f471eb9b1a5dc4dea653455029fa4d0a29c9313e8e84e553023174bfa46a6a0d`
- 大小：208 MiB
- 仅包含 `preload` 所需 payload；未修改 boot、recovery、userdata、super 或 GPT。
- FAT/EFI/参数/ADT/GPU addon/签名代码页审计通过；硬件加速仍未宣称通过。

## 上机判据

刷入后只需采集 COM31 日志，重点看：

```text
MRR GPU row29 UCHE ... ap6e ...
```

`ap6e` 表示 `CP_APRIV_CNTL` 读回为预期值；若仍为 0 或在提交后变化，下一步修硬件初始化时序/覆盖来源。若 `ap6e` 稳定而 facts 仍为 `0xa5a5a5a5`，则问题收敛到 Turnip 的 descriptor/BO 映射或 CPU/GPU cache path，不再继续猜 APRIV。

## 实机结果（2026-12-05）

r41 已仅刷入 preload，fastboot 的 Sending/Writing 均返回 OKAY。
后续 COM31 连续采集 240 秒：`.scratch/mrr-live-20261205-082908`，
原始数据 4,620,993 字节，SHA256 `91070505663a4e2256a4f32874a65ce24f505c55961a4bd5e5619068d5630eef`。

`ap6e` 保持正确，GPU 提交 6/6 结束，但 `BYTE8 FAIL bytes=8422/20480`
且 facts 仍为 `a5a5a5a5`，handoff offers/done 均为 0，Metal 合成未接管。
匹配字节中包含未被着色器改写的初始化区域，不能将该数字当作 GPU 完成比例。
CP 一致性测试 4/4 只证明该 CP 路径，不能据此证明着色器 UCHE 路径正确。

特别更正：诊断行 `pf1` 来自 `0xE12`，并不是 fault 计数。
Mesa A650 的 `freedreno_devices.py` 正常把 `UCHE_UNKNOWN_0E12` 设置为 1。
因此没有依据继续修改 APRIV 或把 `0xE12=1` 当故障。
后续对照完整配套的旧版 A650 用户态栈；r41 内核及 MRR 硬件配置保留。

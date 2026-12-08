# r43：显示刷新节拍与每帧路径复核

> 后续复核纠正：下文把 row25 的 t 解释为等画面超时、把累计帧数除以采集时长计算 9.4 FPS，均不成立。t 来自 GPU SubmitStats；计数必须按设备 uptime 作差。r43 实测仍卡顿，vsync 参数存在不等于 timer 已发事件。准确的补采结果和源码依据见 [r44 记录](r44_scanout_optimization.md)。下文保留为当时诊断历史，不作为已证实的根因。

日期：2026-12-05。r42 已让真实 GPU 计算/渲染通过并接管约 1143 帧合成；本轮只解决“为什么只有 9.4 fps、为什么几乎每次等待都超时”，不改内核、不改 addon、不动 ADT 和信任覆盖。

## 对 r42 采集的重新判读

09:14 采集（`.scratch/mrr-live-20261205-091444`，121 s）里，三处数字必须分开看：

| 数字 | 实测 | 含义 |
| --- | --- | --- |
| `PERF copies=3 copy_us=22517 bytes=16384000` | 3 次 | **启动期**整帧 CPU 拷贝，16,384,000 B = 1600×2560×4；不是每帧成本 |
| `MRR DISPLAY swap=1145 copy=1143 retired=1144` | 1143 帧 | 每帧走 GPU 交接（对应 `GPU_HANDOFF offers=1140 done=1139`） |
| 1143 帧 / 121 s | **9.4 fps** | 卡顿的量化来源 |
| `row25 sub 3451/3451 t3327` | 3327 | `native_gop_wait_stats[1]`：客户端等不到帧的次数，远多于实际帧数 |

即：GPU 数学正确，帧也在走 GPU，但**合成只有 9.4 fps，客户端大部分时间在空等**。

## 已定位的缺口：没有 vsync 源

`drivers/GopFramebuffer/NativeLegacyDisplay.cpp` 的 vsync 段写明：原始显示族通过 `native_legacy_vsync_notify` 向合成器发 type 5 消息，但只有平台子类会从面板 vblank 调用它，**这个子类不在本移植里**；GOP 扫描输出没有 vblank 中断，因此用 work-loop 定时器顶替，而该定时器**只在 `vsync=<Hz>` 启动参数存在时才创建**。

核对：r36–r42 全部 payload 参数与本仓库 `roadmap/` 全文均无 `vsync=`。也就是说这套移植自始至终没有给渲染服务器发过一次 vsync，节奏由 CA 自己兜底。

## r43 改动

仅改启动参数：

- 新增 `vsync=60`（面板 60 Hz）。
- `sheng-build-tag=mrr-r42-reference` → `mrr-r43-pace`。
- 其余参数、内核 SHA、ADT、GPU addon、owner trust 逐字节不变。

镜像：`H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-reference-r43-pace.img`
尺寸 218,103,808 B；参数 766 B（含运行时追加上限 925 < 1000）。
SHA256 `b028c3578a7634a29e77c6d142e6cbc615d4291420f093357f73b5244a778911`。
审计报告为镜像旁 `.verified.json`，`hardware_execution=false`。

## 上机判据

刷 `preload` 后采 240 s，只看三件事：

1. 出现 vsync 事件行（`native_legacy_vsync_observed` 的 armed/sent/late 计数），证明节拍真的建立。
2. `MRR DISPLAY` 的 `swap` 在同样时长内明显多于 1145，目标 ≥ 40 fps 量级。
3. `row25` 的 `t`（等待超时）相对 `sub` 的比例下降到个位数百分比；`GPU_HANDOFF done` 与 `swap` 同步增长。

## 若仍不达标，下一处代码改动（按证据触发，不盲改）

- 若 vsync 已 armed/sent 但帧率仍低：瓶颈在每帧 `waitUntilCompleted`（`GpuScanoutPresenter.h` 的 `present()`），下一步做双缓冲/异步完成，而不是改拷贝。
- 若 vsync 从未 armed：说明没有客户端注册 vsync 通知，需改为由显示驱动按固定节拍主动推进，属于驱动改动。
- 多进程资格测试 `setup=4 vk=-3` 与 `BinaryArchiveMiss` 仍在，属独立问题，不在本轮范围。

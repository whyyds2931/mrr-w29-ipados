# r44：有回退和真机校验的 GPU 拷贝优化

2026-12-05，设备 MRR-W29 / SM8250-AC / Adreno 650。

## 当前实测及纠正

用户反馈 r43 仍严重卡顿。实际刷入的是 r43，SHA256 `b028c3578a7634a29e77c6d142e6cbc615d4291420f093357f73b5244a778911`；不能把 r42 的记录当作当前版本。

补采 `.scratch/mrr-live-20261205-105612`，原始日志 169090 字节，SHA256 `f442266c01f84eb5ae869dd76c8aa73a47a0752da15c80f02b7b355eeb960b07`。用户确认屏幕亮着并滑动，期间触摸报告和系统画面交接均增长：uptime 953 秒 `offers=240 done=240`，1018 秒 `offers=476 done=476 failed=0`。这是该采样窗口内 236/65 ≈ 3.63 次交接/秒，包含用户停顿，不等同固定动画的基准 FPS。证明仍在工作，不能说明流畅。

末次 GPU 提交 `sub 2797/2797`。`PF 476/0 r0 v4/0 t10 a71`，表示最近一次 presenter 调用 10ms，累计平均 71ms。这个时间包含建管线、编码、提交、排队、GPU 执行和完成回调，**不是纯 GPU 拷贝时间**。`G commit-to-complete n954 total89054ms max4783ms mean93348us` 同样包含调度等待。

对 r43 文档的两项纠正：

1. `GpuProbe.cpp` 的 `row25 t` 实际取自 `gSubmit->stats().timeouts`，是 **GPU fence 等待超时**，不是 `native_gop_wait_stats[1]` 的等画面计数。不能由它推断 CA 没有提交。
2. 原 r42 日志累计帧数不能直接除以本次串口采集时长求 FPS：串口会补发历史记录，计数也包含采集前的帧。应按同一日志中 uptime 与计数差值比较。

`vsync=60` 已在 r43 参数中，但 USB 文本没有输出 `native_legacy_prepare_report` 的 vsync 计数；不能据此证明 timer 已 armed/sent。该源码还说明 CA 可依据 IOMFBDisplayRefresh 自己定时，没有注册 vsync 客户端时不发通知不等于完全没有刷新。

## r44 改动

沿用 r42 已通过 fill/compute/triangle 的配套 Metal / metal2vulkan / Turnip 栈。复用当前缓存，仅重编插件前端。

- 新 `scanout_opaque4.ll`：每线程加载/存储四个相邻 32 位像素，保持 RGB 和 alpha=255 的语义。1600×2560 的 aligned BGRX 路径减少至原来的四分之一 shader invocation；这不代表帧率必然提高四倍。
- 仅宽度为 4 的倍数、输入/输出行距均为 16 字节倍数时启用；其他尺寸保留 scalar 路径。
- 首次启用前，在真实 Metal runtime/GPU 执行 68×9 的测试，使用不同输入/输出 padded stride、混合 alpha、超边界 dispatch，回读全部 4096 字节，确认像素和未写区域。未能建立管线或校验失败，保留 scalar 路径。
- `P44 ... t ... a ... w ... q ... x ...`：t/a 为 presenter 最近/平均毫秒，w 为此前等待系统帧依赖的毫秒；q=1 校验通过、q=2 不可用、q=3 数据不符；x 为实际走 vector 并成功完成的帧数。
- 扫描输出回读使用原始像素 OR 0xff000000 比较，符合原 scalar 路径一直存在的 alpha 强制不透明语义。

内核、ADT、EFI、触摸、按键、供电、SMMU、firmware、DDR/GPU 性能参数保持 r43。仅替换 preload 中的图形 addon、对应 trust 和版本标签。r42/r43 镜像及源代码覆盖备份保留。

## 未解决和验收边界

主机验证：实际 AIR 函数体通过本机 LLVM 执行测试（4×1、68×9、1600×2560、1604×17），检查全部像素、alpha、不同 padding、dispatch 边界和分配尾部。匹配的 r42 metal2vulkan 将其编译为 775 words 的 SPIR-V；以 vk12-floor profile 明确启用的 `uniformBufferStandardLayout` 通过 Vulkan 1.2 SPIR-V 校验。它们不代替 A650 真机执行校验。

这是一项具体的拷贝优化候选，**不是已证明的卡顿根因修复**。真实 GPU 自检、进入系统以及交互期间的性能均需下一次刷入验证。

`EntryNotFound _asgDownV/_blendWithAlphaMaskB0` 和严格 `BinaryArchiveMiss` 仍需分别核查；没有通过替换成无关 shader、虚报函数存在、忽略 GPU 等待或绕过失败来消除报错。也没有启用未经本板验证的 DDR/SMMU 配置。

下一次必须检查 q=1、x 持续增加、回读 v 无错误、GPU 无新 fault/restart，并用同样交互期间的计数差和耗时分布比较 r43。若 q=2/3，说明优化没有启用，不能称性能修复成功。

## 最终镜像

`H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-r44-scanout.img`

218103808 字节；SHA256 `87a062cdba9cca66cfe2ed19b28546aeda3003e54469d2dfc5e67763498a30bd`。已通过 FAT 回读、EFI/按键驱动、内核与 ADT 身份、真实 shader 嵌入、图形栈版本、逐 4K 代码页签名及 trust 检查；参数含运行时追加上限 928 < 1000。报告为镜像旁 `.img.verified.json`，保留 `hardware_execution=false`。

已仅刷入 preload，Sending/Writing 和 reboot 均返回 OKAY，记录见 `.scratch/r44-fastboot-flash.json`。

## 真机采集 mrr-live-20261205-111329

USB 原始数据 460111 字节，SHA256 `3e4d0b9d87b65a4cc57f33159c720abc2ab657bf476311fdc1907755276e1702`。

```json
{
  "image_sha256": "87a062cdba9cca66cfe2ed19b28546aeda3003e54469d2dfc5e67763498a30bd",
  "capture": "H:\\matepad-linux\\port\\MRR-W29-iPadOS\\.scratch\\mrr-live-20261205-111329",
  "raw_sha256": "3e4d0b9d87b65a4cc57f33159c720abc2ab657bf476311fdc1907755276e1702",
  "bytes": 460111,
  "basic_gpu_pass": true,
  "last_presentation": {
    "frames": 1,
    "failures": 0,
    "result": 0,
    "verified": 1,
    "mismatch_rows": 0,
    "last_ms": 2442,
    "average_ms": 2442,
    "dependency_wait_ms": 0,
    "vector_check": 1,
    "vector_frames": 1
  },
  "last_handoff": [
    1,
    2,
    1,
    3,
    3,
    0,
    0
  ],
  "last_touch": [
    4,
    2,
    0,
    1
  ],
  "performance_improvement_verified": false
}
```

以上是本次采集的实际计数；低帧数/静止画面不能直接当作帧率基准。优化是否改善连续交互，还需结合用户体验及同负载对比。

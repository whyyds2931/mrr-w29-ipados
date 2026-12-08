# r35 Metal 交接修复（2026-12-05）

当前设备运行 **r34-fixed**：已修复初版缺失 EFI 导致进不了 UniXNU 菜单的问题。
真实 USB 日志确认 SpringBoard/backboardd 运行，GPU 初始化和 accelerator 注册成功。
但 GPU 提交仍停在 3/3，CPU 整屏复制约 32 ms，**Metal 系统合成尚未验证成功**。

已找到并修复：

- 设备显示入口读取 `sheng-fb-gpu`，配置/core 却使用 `fb-gpu`，导致 GPU presenter 不创建。
- 设备转发函数漏掉新版接口要求的像素格式参数；现完整传递原始格式。
- 旧日志 `handoff` 实为内存 prepare 次数，显存池计数也是占位值；现输出真实 addon 安装、
  Metal 发现/加载、GPU 接收/完成帧数。

已通过：15 项 porting 检查，实际转发函数的 ASan/UBSan 回归，A650/显示/内核/prelink 构建，
最终 r35 IOAcceleratorES 168 项 ABI 审计，最终 FAT 文件 SHA/EFI/按键配置/ADT/plugin 发布标记/
插件与 Turnip 的 4K 签名页及 trust 覆盖检查。反汇编确认格式从 x5 转发到 x6。
缺少 EFI 的旧 r34 镜像被新校验器拒绝，没有生成通过报告。

产物：`H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-handoff-r35.img`

- 208 MiB，SHA256 `afbebcb1195650548244a77f7821e9c400ac2f96b1d2017cbb8af2ff7ee275ff`
- 完整回读报告在同路径 `.img.verified.json`。
- 启动参数 759 字节，加最大运行诊断后 918 < 1000。
- 内核/Turnip ABI 头一致；board 和 DTS 均 8 GiB；保留本机 GPU/GMU/ZAP/SMMU 参数。
- 保留已验证的 r33 EFI 和按键驱动，以及 r34 的已签名插件/Turnip。
- r35 **已刷入 preload 并重启**（2026-12-05 00:27，设备 UDT6R21714000933 / kona）。
  Sending 4.568s、Writing 0.977s 均 OKAY；随后 reboot recovery OKAY。
  120 秒内 XNU CDC 未枚举，采集 0 字节；不能判断系统是否启动，更不能确认 Metal 成功。
  刷入记录 `.scratch/r35-fastboot-flash.json`，采集结果 `.scratch/mrr-live-20261205-002725/metadata.json`。
  **后续复查已纠正**：00:38 Windows 正常枚举 COM31，VID1209/PID316D、序列号 MRRXNUUSBDEBUG。
  重新连续采集 180 秒，HELLO 和 5 次 STATUS 均 OK，usb=3/er=0/rxo=0/rej=0。
  日志 `.scratch/mrr-live-20261205-003843/`，原始 507395 bytes，SHA256
  `ea9924b069d648bde23bc40b7ca7cbb5e35173e66dab53884f01f072f0fb3310`。
  初次超时仅表示当时未枚举，不能据此判定后续 USB 不存在或系统未启动。

## r35 实机结论

- `GPU_ADDON files=6 written=6 failed=0 error=0 mount=5/0`：安装/挂载成功。
- `GPU_HANDOFF requested=1 stage=2 ready=1`：显示入口开关修复实机生效。
- Metal markers `6800/6801/6a3f/68f2`：插件已进入，找到 Turnip，但创建 device 失败。
- 错误 `PUB no device: no bundled Vulkan device meets the runti`；插件用 `%.40s` 截断
  `nmb_last_error()`，完整拒绝详情不在这份日志。不能断言是缺某个特性；可能是枚举为空、
  runtime floor 拒绝或 device creation 失败，要按实际分支继续查。
- `sub=3/3`、`offers=0 done=0`，CPU copy 最终 26 帧，均值 31073 us。
  **Metal 系统合成没有工作，不能将注册成功写成 GPU 修复成功。**
- SpringBoard/backboardd 运行；触摸最后 reports142/errors2/timeouts2。watchdogd 有 SIGTRAP，
  不能宣称用户态无崩溃。

本次已运行 `.scratch/flash-r35.py` 刷 preload 并单独 reboot recovery。后续用
`.scratch/collect-mrr-live.py --image <r35镜像> --seconds 180` 采集。
验收必须取得 `GPU_ADDON mount=5/0`、真实 Metal/Turnip 工作以及
`GPU_HANDOFF done` 随实际画面更新增长；单凭 `METAL ok` 不判成功。

r34 运行证据：`.scratch/mrr-live-20261204-235444/`。r35 构建日志：`.scratch/r35-build.log`。
源码在 Recovery WSL 的 `~/ipados-research/repos/UniXNU-mrr_w29`，对应说明
`docs/26-r35-metal-handoff.md`。构建使用 E 盘恢复环境，没有改 boot 或 userdata。

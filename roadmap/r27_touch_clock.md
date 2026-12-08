# r27 触摸时钟初始化

2026-12-04 01:26，已仅刷preload成功并重启。USB实机确认时钟初始化修复成功，但PID读取仍超时，触摸不可用；正在构建r28补齐FIFO接收就绪水位。

r26实机已明确触摸失败在SCL_COUNTERS=0，PID尚未读取。IF_DISABLE/active/RX/DMA/GSI/FIFO均0，排除这些接管拒绝条件。PM8150电源键APID13持续读取无错，最后17个HID报告成功，背光恢复455、copy/retired56；唤醒体验未由用户确认。r26采集后期USB断开，原因未定，不能称完整600秒稳定通过。

r27按上一级本机Linux实现触摸SE5独占时钟与400kHz时序：GCC TCXO=38.4MHz/2=19.2MHz；DFS开启核验8槽并选择XO直通，否则只配置本SE的RCG；空闲/取消确认后设置M_CLK21、SCL502c16并回读。保留失败停用与电源键独立运行。不是使用MatePad11触摸常量。

主机ASan/UBSan、20000次Linux解码差分、时钟/总线故障测试、完整内核、原版HID ABI、预链接、最终FAT回读和15项checker通过。实机setup result0、DFS槽0/XO表项1、M_CLK21/SCL502c16回读成功；20次PID超时后停止。r27日志tries只计成功事务，不能将tries0解读成未发命令，r28同步修正失败计数。

- 镜像：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-touch-clock-r27.img`，208MiB。
- SHA256：`e6328e576b66d399edaf0c4c2fdce7350fee859381a3d9d6a7d62bfca1ded7a3`。
- flash：Sending4.594s、Writing1.172s，均OKAY、退出0；重启OKAY。
- 日志：`.scratch/mrr-live-20261204-012602/`。
- 设备实现记录：`/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/docs/18-r27-touch-clock.md`。

保留r24可进入锁屏的8GiB逻辑Data/1GiB常驻预算、双背光、USB、EFI与trustcache；不写userdata/boot/patch/recovery/super/GPT。

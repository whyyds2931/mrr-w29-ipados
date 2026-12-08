# r28：补齐 FIFO 接收就绪初始化

2026-12-04。r27实机已证实时钟修复成功，但20次PID事务超时。对照本机Linux `qcom-geni-se.c geni_se_init/geni_se_io_init`，发现遗漏RX_RFR_WATERMARK及DMA_GENERAL_CFG中的本SE时钟门控初始化。

r28设置RFR为硬件报告FIFO深度（e24 bits21:16，接受2..32并回读）；RX水位维持1，便于83字节大帧及时分批排空；e30低4位仅本SE内部时钟门控，不开启DMA。超时保存取消前phase、累计/当前IRQ、STATUS/IOS、TX/RX FIFO、CMD、M_CLK/RFR及IRQ_ENABLE，并读取GPIO36..39状态。修正PID失败事务尝试计数。未写PMIC、复位脚或触摸固件；RFR遗漏是已确认实现差异，尚不能断言为实机超时的唯一原因。

ASan/UBSan全部通过，覆盖20000次Linux解码差分、FIFO/时钟/PON故障、RFR无深度/回读失败拒绝及RX超时证据保存。完整内核/原版HID ABI/预链接/最终FAT回读和15项checker通过。

- 镜像：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-touch-fifo-r28.img`，208MiB。
- SHA256：`6ce4d389b2d72259842c54a9a4530dd3664e6aba387ddf36f25a793802826ee2`。
- 预链接kernel：`2ef8b892707fffc57ba704d4c6611c40d0019c677fb5fe9642f2b3937aea3529`。
- FAT内最终kernel：`47bce1181c0c1947a2522a8b09f06a113b42f54cffaf2c6b94a1ebb3ace22b0c`。
- EFI/Data/trustcache保留r24，ADT仅random-seed变化、args656字节；诊断字符串与强符号已回读核验。

2026-12-04 01:32用户确认fastboot就绪，身份/hash/preload容量核验后仅flash preload：Sending4.588s、Writing1.205s均OKAY，退出0；reboot OKAY。采集`.scratch/mrr-live-20261204-013229/`。实机结果待验收，不能将编译通过记为触摸成功。

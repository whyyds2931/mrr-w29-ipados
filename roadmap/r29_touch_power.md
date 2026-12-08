# r29 触摸供电与复位

2026-12-04 01:41，仅刷preload成功并重启。实机第一次读取即成功识别GT7382，电源请求全部完成、总线恢复高电平，已开始正常读帧（errors/timeouts/bad均0）。HID服务存在，等待用户点按/上滑验收真实交互。

r27解决时钟/SCL初始化，r28补接收就绪水位；实机进一步明确写事务已消耗TX FIFO但不完成，SDA/SCL低，reset38仍输入下拉。没有读到PID，触摸仍不可用。上一级Linux会开启并保留两路触摸电源；XNU此前未实现这一步。

r29依据本机Linux与华为MRR/W29_VA源码，通过RPMh请求ldoa13=3.008V、ldoc1=1.8V及HPM/enable，按本机时序保持GPIO38低后释放、等440ms再读PID。通用有界RPMh传输参考gts/umi，电源名/电压/引脚/协议均为MRR，未使用参考机型的STM/Novatek配置。只允许六次固定本机rail请求，数据库和TCS状态核验失败即停止。

主机电源模型故障测试、原有20000次Linux帧差分、FIFO/时钟/PON测试均通过ASan/UBSan。完整内核/ABI/预链接/镜像回读与15项checker通过，不能据此声称实机触摸已恢复。

- 镜像：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-touch-power-r29.img`，208MiB。
- SHA256：`20be48094eb0f02c5936c28c6eeda6b485093565a1808e33f22b1814b0593675`。
- 刷入：Sending4.577s、Writing1.166s均OKAY、退出0；reboot成功。
- USB日志：`.scratch/mrr-live-20261204-014151/`。
- 实现与来源：`/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/docs/20-r29-touch-power.md`。

保留r24 Data/EFI/trustcache与双背光，仍只刷preload。r27/r28此前日志与镜像保留，不覆写历史记录。

实机t116：frames469、reports467/attempts467、errors0/timeouts0/bad0、service1/stopped0。显示copy=retired=6、pair455。已请求用户点按/底部上滑；报告成功证明传输到原版IOHIDDevice，UI实际响应仍待用户确认。当前不声称多点、手写笔、边缘手势或休眠稳定性验收完成。

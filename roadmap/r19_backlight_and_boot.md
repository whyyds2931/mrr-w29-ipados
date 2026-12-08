# 当前实机进度：r20 背光已恢复，USB 时钟接管与界面停帧待修复

更新时间：2026-12-03。

r18 已仅刷入 preload，发送和写入均 OKAY。等待后屏幕从 DarwinBoot 交接画面进入
黑底苹果标志。用户报告停留数分钟，并反馈左右亮度不一致；尚未验证到锁屏。
静态画面不能单独证明内核死锁，半屏亮度差异也不能直接归因为一条 DSI 未驱动。

r19 已修正的源码问题：

- 厂商设备树 `i2c@988000` 对应 wrapper0 SE2；旧驱动误投票 SE3 时钟。
  依据厂商及主线时钟源码改为 `0x52008` bit12、halt `0x1726c`。
- RT8555 亮度按本机已验证的 Linux 驱动连续写入 `{0x04, low, high}`，读回确认，
  保留 reg05 高位，恢复双路 I2C 调光模式。
- 两路初始化完成后才发布控制服务；写失败不再伪记成功，有界退避后异步重试。
- 启用真实启动/进程/退出/显示状态；15秒无新帧时诊断页恢复显示。
  模式2持续运行，不使用复位探针，不在观察期限到达时主动冻结系统。

主机生产状态机测试已通过（包含两路先后顺序、总线失败、读回不符、目标变化和
持续诊断不冻结）。内核构建、有效镜像检查和实机结果在下方追加。

源码位置：WSL Ubuntu-22.04 的 `/home/whyyds/ipados-research/repos/UniXNU-mrr_w29`。
完整硬件出处、实现说明在设备仓 `docs/10-r19-backlight-status.md`；结构化记录在
`porting.toml`，15项记录检查通过。

保护约束：仅刷 preload；不改 userdata/boot/patch/recovery/super/GPT。
没有引入依赖 Novatek 的 ShengHidInput，MRR 的触摸仍需 Goodix 实现。

r18 镜像：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-display-load-r18.img`。
SHA256：`7489ba04dc6b819607bf8f6a77c45504fb5afd6d332fd4d22310202f01da43e4`。

## r19 结果

内核构建、预链接、208MiB FAT 镜像回读校验完成。确认进程采样、显示交接、退出记录
在最终内核中均为真实强符号，非弱占位；启动参数602字节，无复位探针。

镜像：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-backlight-status-r19.img`。
SHA256：`4b78c3ebbe678b8d07d2f9d87786c6d3dbd8804101ab563ffd43f83f3cd4b58a`。
校验清单：镜像旁同名 `.img.verified.json`。
预链接内核 SHA256：`6722ac62f1fc5b4f16f0f27573742d1bf89a12998457d873d3923e40a5be333d`。

已刷入设备 `UDT6R21714000933`：product=kona、preload=0x57800000；
Sending 212992KB OKAY（4.564s），Writing preload OKAY（1.019s），退出码0，reboot OKAY。
刷机工具先尝试的只读 fetch super 返回 unknown command，不是向 super 写入，也不影响此次写入成功。
原始日志在项目 `.scratch/r19-fastboot-flash.log`、`.scratch/r19-fastboot-reboot.log`。

用户照片1796307036547.jpg已反馈：120秒内核/进程采样仍活跃，SpringBoard/backboardd存在，
显示复制6次且成功退休6次。BL stage2、initial74/-1、errors124、last0x102、done12，
第二路背光仍有总线错误，服务未发布。r19未解决双路背光；该截图不支持整机死锁结论。

后续r20：已发现GPIO使能函数错误清EGPIO_ENABLE、让出GPIO154控制权。
已按Linux pinctrl语义修正，并按厂商DT显式设置两组I2C管脚。用户追加USB问题后，
发现USB早期报错被弱空函数丢弃；现已接入真实持久显示与phase/error/qcom/domain状态。
Windows的现存未知USB设备在HS08，平板fastboot在HS10，不混为一谈。
详见WSL设备仓 `docs/11-r20-gpio-ownership.md`。

r20最终镜像已完成构建/测试/FAT校验：
`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-gpio-usb-r20.img`，
SHA256 `b1511f1bbe51640b27f289da9ee64d4d3a8ac7d0effb5a681cb54822714e9604`。
2026-12-03 22:31（北京时间）已按用户授权刷入设备 UDT6R21714000933 的 preload。
刷前 SHA256 与上述记录一致；Sending 212992KB OKAY（4.580s），Writing preload OKAY（0.912s），
退出码0，22:31:25 reboot OKAY。工具的只读 fetch super 返回 unknown command，不影响 preload 写入。
原始日志：`.scratch/r20-fastboot-flash.log`、`.scratch/r20-fastboot-reboot.log`。
重启后首次主机查询尚未枚举目标 CDC；等待实机状态页和左右亮度反馈，USB硬件根因尚未确认。

## r20 实机验收与当前卡点

照片 `C:/Users/聆语/Downloads/1796308338660.jpg`（26秒）和
`C:/Users/聆语/Downloads/1796308537283.jpg`（223秒）提供同轮前后状态。
用户随后明确反馈“左右亮度已一致”。

- 背光通过本轮验收：223秒 BL stage=4、pair=455、initial=74/74、req=455、
  errors=0、last=0、timeouts=0、done=30。驱动仅在两颗芯片读回都等于目标时报告pair；
  配合肉眼反馈，可以确认r20修复了此前左右亮度不一致的问题。
- USB仍未枚举：两张图均 phase=5、err=6、qcom=3、core=0、domain=0/0、polls=0。
  对照实际模块枚举，分别为 REFUSED、INHERITED_STATE_REFUSED、QusbClockOff。
  检查已通过GDSC电源位和BCR复位位，三个必需CBCR中至少一个CLK_OFF置位；
  代码在读DWC3核心之前返回。core/domain的零是未执行的初值，不能当作成功。
  目前缺少三个CBCR原始值，尚不能指定master/sleep/mock-UTMI中的哪一路，也不能声称PHY或SMMU失败。
- 223秒系统仍运行：SpringBoard p26、backboardd p147存在，进程exec事件持续到223秒。
  COPY calls=6/status=0/retired=6；证明复制已完成6次，不能证明画面持续更新或锁屏已出现。
- cryptexd p270/p271记录sig=6、ns=18、sub=2；XNU reason.h中18是OS_REASON_LIBSYSTEM。
  这是用户态服务异常退出的线索，尚无abort文本，不能据此认定它就是停帧根因。
  residentKiB接近RAMDISK容量不等于已经取得APFS ENOSPC证据。

参考核查：MatePad 11的QcomXnuUsbDebug同样依赖继承时钟，ResumeClocks/RestoreClocks
只有声明没有实现；其DbyTouch.cpp仅有只读USB探查。Tab S7+的BootLog.c也只在
电源和master时钟可用时读取核心。因此不能把参考机诊断代码当成本机已实现的USB初始化。
后续修复应补齐有依据的板级USB交接/初始化，保留私有转换DMA域；继续查停帧的用户态日志。
本轮仅分析和记录实机反馈，未生成或刷入r21。

用户纠正后，USB修复依据改为上一级**本机Linux consolidated-v12**的最终DTB、运行日志和驱动。
已校验最终DTB哈希并发现六路时钟、UTMI/PIPE选择和独立USB2 PHY初始化缺口；
详见 [MRR Linux USB核对](r21_mrr_linux_usb_reference.md)。MatePad 11的同模块不再作为板级修复依据。

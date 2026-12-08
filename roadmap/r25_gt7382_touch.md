# r25 本机 GT7382 触摸

2026-12-04：已完成独立 GT7382 → iPadOS HID 的源码实现、测试、内核构建和镜像回读。**00:57 已仅刷 preload 成功并重启，触摸实机验证进行中。** 刷前核验序列号UDT6R21714000933、product=kona、preload=0x57800000及镜像SHA256一致。Sending 4.589s/Writing 1.085s均OKAY、退出0，reboot OKAY。fastboot预检fetch super返回unknown command，是只读预检不支持；未写super，不影响preload成功结果。USB采集目录`.scratch/mrr-live-20261204-005724/`。

## 镜像

- `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-gt7382-touch-r25.img`
- 大小：218103808 字节（208 MiB）。
- SHA256：`a6a538541ed6a6fa575b33d1d2436746d3aa1b8fc5fda610f7cf09941b32ecdd`
- 最终 FAT 中 kernel：`ff44ab3df36bc775d1f19ac0c390e710cd1e1bee69e278fe527a5257e8bac5b4`
- 预链接 kernel：`1f838f08be34db5b099a6955d75fbf6c799c083561acd59e9616bc500f0e7e1d`
- 回读报告：镜像旁同名 `.verified.json`；工具 `.scratch/verify-r25.py`。

与已进锁屏的 r24 比较：只增加 `mrr-touch=1`、版本标签/标题及触摸代码/日志；参数656字节。8GiB Data seed、UUID、1GiB常驻预算、两个EFI及trustcache保持，ADT只有随机种子不同。没有启用持久Data，没有改写Linux分区，没有添加自动重启。

## 触摸实现

硬件依据上一级**本机 Linux**，不是MatePad11：I2C13/a94000/地址5d，GPIO36/37 SOUTH mux1，reset38/irq39；电源L13A/L1C保留固件状态。读取PID7382后，17字节帧头加最多83字节完整帧，校验后ACK，不下载固件、不改NVM。

独立FIFO状态机，活跃250us定时器，空闲4ms。首版采用Linux驱动的轮询回退，未接XNU硬件IRQ。25ms超时cancel→abort；无确认时停止触摸，不继续访问失控总线。连续坏帧释放触点，十指全替换先抬手再复用路径。硬件ID稳定映射0～9，避免Apple路径范围限制；confidence包含抬手报告，避免误判为掌触。

独立板级HID接入，不选择依赖Novatek的目录组件。审计原版21H461 IOHIDDevice的指令身份、208字节实例、207槽虚表与调用ABI；不修改原版HID代码。报告成功才更新已发送触点状态。

## 验证

- 20000次随机/坏帧/截断对照本机Linux原始解码器，逐字段一致。
- ASan/UBSan：十指全替换、单指保留、最终抬手、坐标边界；FIFO分批1/4/17/66/83字节、短读、NACK、超量FIFO、cancel/abort不响应。
- 完整内核、预链接、原版HID ABI审计通过，15项porting checker通过。
- FAT回读确认触摸入口为强符号、诊断文本和板级标识实际存在，Data/EFI/trustcache保留。

## 下一步实机验收

后续更正：用户确认r25实际进入锁屏后黑屏。t302背光req0/pair0，t307正常关闭显示图层reason5，系统USB和进程持续到t598；600秒采集正常结束，raw467960字节，SHA256 `fa612063055b849e583450f9355fdb033ff5d953bc693f72bf34dc110171f178`。watchdogd约t318的SIGTRAP晚于黑屏，不作为黑屏根因。后续r26补控制器接管与独立PM8150电源键，不能把本版触摸失败归为整机死锁。

已刷入后的首轮结果：USB COM31恢复，HELLO/STATUS返回OK。触摸stage=-3/cfg03000011，PID/tries/frames/reports均0，说明prepare拒绝且尚未开始PID读取；不是已发生I2C超时。已确认协议I2C和SE时钟启用，剩余FIFO禁用/SCL为零/主命令active/RX残留尚无字段区分。Linux的FIFO禁用分支使用GPI DMA，不可跳过检查强行用FIFO。触摸暂不可用，未标实机通过。采集计划600秒，以下目录持续落盘；本记录写入时采集仍在运行，不宣称10分钟稳定性通过。

用户恢复fastboot后核验序列号`UDT6R21714000933`、product=kona、preload大小0x57800000及镜像哈希；只刷preload，成功再重启。持续采集USB日志并让用户触摸。`MRR TOUCH`每5秒给出stage/PID/frames/reports/service/errors等，可分别判断硬件采集、HID接入和上报状态。reports增加不等于SpringBoard已响应，还需确认点按、拖动、多指和坐标方向；底边系统手势未验收。

r24之后黑屏/短按无反应/USB失联尚未定因，不把本轮触摸实现视作已修复该故障。若仍无法恢复fastboot，先恢复供电与设备连接，不能盲刷或改其他分区。

设备仓详细源码、来源、测试及构建脚本见`/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/docs/16-r25-gt7382-touch.md`。构建日志`/home/whyyds/ipados-research/mrr-r25-touch-build.log`、`mrr-r25-touch-payload.log`。

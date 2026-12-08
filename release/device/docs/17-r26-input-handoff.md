# r26：触摸控制器接管与电源键

2026-12-04。r25用户确认先进入锁屏、随后黑屏，因此“无法进入锁屏”已更正。t297背光455，t302出现req0/pair0，t307显示reason5（正常接受的全图层关闭），COPY/retired24，背光无错误。到t598 USB与进程采样持续正常，SpringBoard/backboardd仍在；数据盘仍可写。watchdogd在约t318发生SIGTRAP，晚于黑屏，不能据此认定它是黑屏原因。

完整r25采集`.scratch/mrr-live-20261204-005724/raw.bin`：467960字节，SHA256 `fa612063055b849e583450f9355fdb033ff5d953bc693f72bf34dc110171f178`。采集600秒正常结束，20次HELLO/STATUS响应以metadata为准。此证据证明该观察窗口内系统活着，不是完整休眠/唤醒稳定性验收。

## r25触摸失败机制与证据边界

stage=-3、cfg03000011、PID/tries/frames0表示初始化检查拒绝，还没进行GT7382读取。已确定SE运行I2C协议且M clock enable有效；缺少原始寄存器日志，无法在FIFO禁用、SCL计数0、busy命令、RX残留之间断言实际原因。r25要求“固件留下可直接用的空闲FIFO”不完整。

## r26修改

- 按本机Linux`drivers/soc/qcom/qcom-geni-se.c`的`geni_configure_xfer_mode`与FIFO_IF_DISABLE寄存器定义，仅接管触摸SE。先取消/终止遗留主命令并等待确认；idle后关闭GPI event路由、选择FIFO模式，清FIFO_IF_DISABLE并读回确认，排空有界旧RX数据，初始化本SE输出默认状态与clock gating。未写固件RAM、未复位共享wrapper、未改变全局DMA或SMMU。SCL计数未知/为0仍拒绝，不猜源时钟。
- 保留原始IF_DISABLE/SCL/active/RX/DMA/GSI/FIFO-control快照，`MRR TOUCH_SETUP`每5秒输出具体拒绝原因。prepare拒绝不会再阻止HID服务或电源键启动。
- 独立PM8150实体电源键输入：本机`sm8250.dtsi`的SPMI core=c440000、observer=e600000、cnfg=c40a000、EE0；`pm8150.dtsi`与MRR common.dtsi的SID0/PON0800/pwrkey，Linux`pm8941-pwrkey.c`的RT_STS0810 bit0。
- 按`spmi-pmic-arb.c`v5规则核验version/count、查PPID008/APID，优先EE0所有者，只通过observer发单字节EXT_READL。没有PMIC寄存器写，没有改长按复位、IRQ或充电配置。20ms周期、两次一致采样消抖；静默事务停止复用channel，不自旋。真实按下/释放发HID Consumer Power report2；不自动生成按键，不把背光强制常亮。
- `MRR POWERKEY`记录stage/version/APID/reads/errors/raw/down/reports/status/hid。物理键到系统唤醒的实机路径尚未验收。

## 验证

主机ASan/UBSan通过：原有20000次本机Linux帧解码差分；FIFO带残留及GPI配置接管、busy取消完成、超时不重用、无SCL拒绝；PON read-only命令地址、按下/释放消抖、错误不伪造按键、静默不重复提交。完整内核/预链接、原版HID ABI审计、最终FAT回读和15项checker均通过。

产物`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-input-handoff-r26.img`，208MiB，SHA256 `5341c51c5594ff7c6fe6ef365c27c77aec6571939c0b7c4d7efe8275c1e6929a`。最终kernel `c7f9f5c1d9343ead5bbf6e13de32bd108b8abcd91431e57105125a3cb9c50381`，预链接kernel `ff55abecf76ec4b60610c05be3f18968d535d9aadd3261e715b60a21eed22331`。EFI/Data/trustcache与r24保持，ADT仅randomseed变化，args656字节。

2026-12-04 01:13身份与镜像哈希核验后仅刷preload成功：Sending4.593s/Writing1.192s均OKAY，退出0，reboot OKAY。采集`.scratch/mrr-live-20261204-011358/`：TOUCH_SETUP的SCL=0/result102，其余接管状态均0，已确定时序未初始化；PID尚未读。PM8150 version50010000/APID13，持续读取无错误，观察到6个成功HID实体按键报告。触摸仍不可用；r27直接修复时钟初始化，见18号记录。

仅preload刷入范围不变。保留r24已进锁屏的Data seed、双背光、USB取证，不禁系统服务、不自动重启、不用假事件掩盖问题。下一步验证PID与触摸、实体电源键亮灭屏；若电源键已有读取但无HID/唤醒响应，应按记录分段定位。

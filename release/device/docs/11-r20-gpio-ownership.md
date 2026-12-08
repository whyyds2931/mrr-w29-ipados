# r20：RT8555 使能控制权与 I2C pinmux

## r19 真机证据

用户照片 `C:/Users/聆语/Downloads/1796307036547.jpg`，状态页时间120秒：

- LIVE / OS and diagnostic recording continue；IRQ=872314，monitor=120，PROC passes=59。
- launchd、SpringBoard(p27)、backboardd(p57)存在，120秒仍有进程exec事件。
- DISPLAY stage=10，PM=4；COPY calls=6、status=0、retired=6。并非从未发布显示服务。
- BL stage=2、pair=-1、initial=74/-1、req=0、errors=124、last=102、timeouts=0、done=12。
  last 按 `%x` 显示，0x102 是 engine1 + GeniErrBus，不是错误码十进制102。
  第一颗完成11次初始化写和一次初值读；第二颗未完成初始化；亮度控制服务尚未发布。
- watchdogd 有SIGTRAP退出；IOMFB_FDR_Loader exit=1。还没有证据证明这些是停帧根因。
- RamBlock capacity=32MiB、residentKiB=24260，不代表APFS可用空间；不据此断言ENOSPC。

这张照片证明该时刻内核和用户态仍运行，不能继续称为整机硬死锁。
它也证明r19没有修复第二路背光，应继续修GPIO/总线链路。

## 硬件来源和修改

本机 `matepad-linux-kernel/drivers/pinctrl/qcom/pinctrl-sm8250.c`：

- GPIO154在WEST，function9为egpio；GPIO10在NORTH。
- PINGROUP定义 EGPIO_PRESENT bit11、EGPIO_ENABLE bit12、mux bits2..5、drive bits6..8、OE bit9。
- `pinctrl-msm.c:232` 起：只有选择egpio功能时才清ENABLE；GPIO/QUP功能在PRESENT为1时应设置ENABLE，以取得控制权。

旧 `drivePadHigh()` 无条件清bit12，与Linux语义相反。r20改成在PRESENT时设置ENABLE，
保留其它位；输出锁存器先置高，之后切GPIO输出，回读cfg、IO和所有权。

厂商 `mrr-vendor-kernel-src/arch/arm64/boot/dts/vendor/qcom/kona-pinctrl.dtsi`：
qupv3_se2_i2c_active 使用GPIO115/116、qup2、2mA、bias-disable；
qupv3_se11_i2c_active 使用GPIO60/61、qup11、2mA、bias-disable。
主线sm8250 PINGROUP确认二者都是mux slot1，分别NORTH与SOUTH。
TLMM tile基址沿用已核对的WEST=0xf100000、SOUTH=0xf500000、NORTH=0xf900000。
r20显式配置这4个引脚，清GPIO OE交给QUP外设，设置2mA且无内部上下拉，取得控制权。
没有进行GPIO总线脉冲、修改I2C固件或猜测新地址。

状态页新增BLP行：两根使能脚的cfg前后值/IO、两组I2C pinmux回读、pad错误位与原始M_IRQ。
这用于验收实际所有权；源码推断不能冒充实机已成功。

## 验证

生产寄存器变换函数在 `MrrRt8555Pins.h`，测试验证EGPIO所有权、非EGPIO保留位、
GPIO驱动强度保留、QUP mux/2mA/无上下拉与不相关位保留。
连同原有双RT8555事务和模式2不冻结测试，ASan/UBSan、Wall/Wextra/Werror全部通过。

## USB 未枚举的调查

用户追加询问USB为何仍未出现。XNU目标为VID1209/PID316d、serial MrrXnuUsbDebug，
不是Android ADB或fastboot。Windows当前未枚举此设备。
主机现存描述符错误设备在HS08，平板最近fastboot在HS10；两者不能混为一谈。

发现MRR的BootProgressStubs.c把boot_progress_persist实现为空，USB模块早期fail()
调用它后，错误文本被直接丢弃。r19状态页也没有读取qcom_usb_debug_get_status。
因此缺少现场phase/error/qcom/domain证据，不能宣称具体时钟/PHY/DMA根因。

r20补上真正的持久消息接收器（有界CPU拷贝、不在USB锁中画屏），每秒从真实API采集状态，
屏幕42/43行显示phase/error/qcom/domain/polls/trace与初始错误消息，长消息余段用37行。
新版本仍不复位探测、不盲改USB时钟或SMMU；需由下一次启动的错误码定位失败环节。
原先已生成的纯GPIO r20候选未刷入，最终镜像采用gpio-usb-r20命名，避免混淆。

最终内核构建及预链接成功；208MiB FAT镜像回读通过，确认USB状态getter与持久显示
均为真实强符号，未再绑定空实现。仅允许写preload，仍使用EFI/UniXNU路径。

最终镜像：`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-gpio-usb-r20.img`。
SHA256：`b1511f1bbe51640b27f289da9ee64d4d3a8ac7d0effb5a681cb54822714e9604`。
预链接内核：`d5ad45ba60fec43a88d234f1c4e02b05716eb2a32eb30e2b3e489652579f8e2d`。
镜像内核：`414d9684419ed4317ec586e55ee059895692d9b3135073705a4a8b6feda3c70e`。
EFI、TrustCache、Data seed与r19相同，ADT仅随机种子变化，启动参数602字节。
2026-12-03 22:31（北京时间）已按用户授权刷入 UDT6R21714000933 的 preload，刷前SHA256一致。
Sending 212992KB OKAY（4.580s），Writing preload OKAY（0.912s），退出码0；22:31:25 reboot OKAY。
工具先尝试的只读fetch super返回unknown command，不影响preload写入；未写其它分区。
Windows项目日志：`.scratch/r20-fastboot-flash.log`、`.scratch/r20-fastboot-reboot.log`。
重启后首次主机查询尚未枚举目标CDC，等待实机USB/BLP/BL状态页和左右亮度反馈。

## r20 实机结果（2026-12-03）

证据：用户照片1796308338660.jpg（26秒）、1796308537283.jpg（223秒），位于
`C:/Users/聆语/Downloads/`；用户随后确认“左右亮度已一致”。

223秒：BL stage=4 pair=455 initial=74/74 req=455 errors=0 last=0 timeouts=0 done=30。
`MrrRt8555Backlight.cpp`仅在两颗芯片读回都等于target时报告pair，故两路初始化、
调光写入和读回均通过；结合肉眼反馈，本轮双背光修复验收通过。

USB两图均phase=5 err=6 qcom=3 core=0 domain=0/0 polls=0，即
QCOM_USB_DEBUG_REFUSED / QCOM_USB_DEBUG_INHERITED_STATE_REFUSED / QusbClockOff。
实际调用在`QcomUsbInspectInherited`检查前三个CBCR时失败：GDSC电源位和BCR复位位
此前已通过，DWC3核心读取尚未执行，DMA安装也未执行。core/domain的0不是成功证据。
MRR profile的前三个CBCR为GCC+0xf010（master）、+0xf018（sleep）、+0xf01c（mock-UTMI）；
至少一个CLK_OFF bit31为1，但照片没有原始值，尚不能指定哪一路或推断PHY状态。
这解释了当前CDC不枚举；缺口是继承状态不满足要求而原生路径没有时钟恢复。

参考核查：dby_w09同模块只有ResumeClocks/RestoreClocks声明，没有实现；
`DbyTouch/DbyTouch.cpp`的USB段为只读探查。gts7xlwifi的`BootLog.c`也是条件式只读状态采样。
当前不能将这两段当作已验证的板级USB启动算法；后续应核对固件停止DMA与时钟关闭的交接，
或实现有硬件来源的重新初始化，仍使用私有转换DMA域。

223秒SpringBoard p26/backboardd p147仍在，exec事件继续；COPY calls=6/status=0/retired=6。
目前有成功复制，未验证到持续更新或锁屏，不能称整机硬死锁。
cryptexd p270/p271重复sig6/ns18/sub2；XNU bsd/sys/reason.h定义ns18为LIBSYSTEM，
缺少abort文本，尚不能确定具体原因或它与停帧的因果关系。RAMDISK resident计数不能代替APFS空间查询。
本次仅记录与分析，无新镜像、无额外刷写。

# r29：GT7382 本机供电与复位

2026-12-04。r28明确超时位置是WriteDone(phase2)，累计只有TX watermark40000000，TX FIFO已空、RX未开始，active41/IOS0；GPIO36/37 CFG4、IN_OUT0；reset38和IRQ39为CFG1/IN_OUT0（输入下拉）。时钟/RFR初始化已成功，故不能再把PID失败归结于接收FIFO。尚不能只凭低电平断言具体哪路电源关闭，但“依赖固件保留触摸可用状态”的前提已经不成立。

## 本机资料

- Linux `H:/matepad-linux/dts/sm8250-huawei-mrr-w29-common.dtsi` 与 bringup：VCC vreg_l13a=3008000uV、IOVDD vreg_l1c=1800000uV，boot-on/always-on；旧实机记录明确关闭这些电源后I2C会超时。
- 华为 `mrr-vendor-kernel-src/arch/arm64/boot/dts/vendor/qcom/kona/MRR/W29_VA/huawei_tp.dtsi`：pm8150_l13 3008000uV、pm8150a_l1 1800000uV、GPIO38/39、GT7382@5d。与本机Linux的ldoa13/ldoc1命名对应。
- 同厂商 `drivers/devkit/tpkit/3_0/panel/gt8x/gtx8.c`：reset先低，VCC开启→5us→IOVDD开启→15ms→IRQ输入/reset高；GT7382 reset低10ms、高后等待440ms（gtx8.h GT73X_QCOM_AFTER_RESET_DELAY）。没有复制厂商配置/固件下载/ESD写入。
- 本机Linux sm8250.dtsi：cmd-db80860000/20000、APPS RSC DRV2=18220000、TCS偏移d00，active两槽。`qcom-rpmh-regulator.c`：VRM word0毫伏、word8模式、word4开启，PMIC5 LDO HPM=7。

## 实现与限制

`MrrTouchPower.h`只允许六个固定请求：ldoa13 (3008mV,HPM7,on1)，ldoc1 (1800mV,HPM7,on1)。资源地址从设备cmd-db查找并验证，不硬编码另一机型的PMIC寄存器/rail地址。仅RSC TCS窗口允许写；IMEM/cmd-db只读。

复用gts/umi经验证的**通用RPMh传输** `T970Rpmh.inc` 为 `MrrTouchRpmh.inc`，保留其来源与BSD许可。它不决定MRR电压、引脚、触摸协议；3.3V/ldoa14/STM等参考板配置没有调用。先核验RSC v2布局、cmd-db指针/魔数/版本/边界/VRM类型、两ACTIVE槽均空闲，再发请求；只清本槽IRQ，保留其他槽及IRQ位，确认issued+complete及idle后恢复槽。单次20ms上限，失败后停止，不重用未确认TCS，也不撤销未知的固件电源vote。当前MRR所选代码没有其他RSC DRV2 writer，未来新增GPU/无线RPMh请求前必须引入共用序列化。

只在触摸SE协议I2C且idle时上电。GPIO38先低，六次vote成功后等待IOVDD15ms，再等待reset低10ms并释放，IOSleep440ms后才读PID；等待可让出CPU。保留时钟/FIFO/协议与原版HID。失败仅停触摸，独立PM8150电源键仍启动。

## 测试

ASan/UBSan的RPMh模型验证精确六次本机rail请求，禁止对cmd-db/PMIC/睡眠唤醒TCS写；覆盖数据库指针错误、错误slave、越界记录、RSC版本/忙、超时隔离/不重复写、错误完成停用、CPU IRQ恢复、无关IRQ和原槽恢复。既有Linux帧差分20000次及FIFO/时钟/PON测试也通过。完整构建与实机待验收。

完整内核、原版HID ABI、预链接、FAT最终镜像回读及15项checker通过。镜像`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-touch-power-r29.img`，208MiB，SHA256 `20be48094eb0f02c5936c28c6eeda6b485093565a1808e33f22b1814b0593675`；预链接kernel `9de3e4075c95b6e2f9f65b26e9ab49248b82dd8d82dda60a7fda702008e07f70`，最终kernel `1900c82e99c2d2b0ad82ce869ed2517f4993693d01462b238bf20d3702725324`。r24 EFI/Data/trustcache保留，ADT仅random-seed，args656字节。

01:41用户回复fastboot就绪后，身份UDT6R21714000933/kona/preload0x57800000、镜像SHA核验，仅flash preload：Sending4.577s/Writing1.166s均OKAY，退出0；reboot OKAY。USB采集`.scratch/mrr-live-20261204-014151/`，实机待验收。

## 首次实机结果

USB确认 `TOUCH_POWER step6 rc0 addr42f04`：六次本机rail请求均完成，cmd-db80860000/v1、DRV20000。GPIO36/37电平由0变1，reset38 CFG200/IN_OUT3（输出高）、IRQ39输入高。`TOUCH stage4 pid32383337 tries1 frames2 errors0 timeouts0 bad0 stopped0 service1`：第一次PID读取即为ASCII7382，已开始读帧，HID服务存在。初始帧可能是空触点，尚未据此声称用户可交互。已请求用户在锁屏点按、底部上滑，等待真实触点/HID和用户体验验收。

后续t116实机：frames469/reports467/attempts467，errors0/timeouts0/bad0，service1/stopped0。显示copy=retired6，背光pair455；真实触点已到原版IOHIDDevice。UI点按/手势响应待用户确认，未验证多点/笔/完整休眠。

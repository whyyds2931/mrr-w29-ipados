# r27：初始化 GT7382 的 GENI I2C 时钟

2026-12-04。r26 实机 TOUCH_SETUP：if=0 scl=0 active=0 rx=0 dma=0 gsi=0 fifo=0 result=102。协议3、M_CLK=11；触摸尚未发送PID命令。拒绝点已确认为未初始化SCL，而不是FIFO/GPI/busy。电源键version50010000/APID13，读取无错且观察到6个成功HID报告；这不等于用户已确认物理键唤醒。

## 本机来源与实现

- `/home/whyyds/matepad-linux-kernel/arch/arm64/boot/dts/qcom/sm8250.dtsi`：xo_board38.4MHz，GCC的bi_tcxo来自RPMH_CXO_CLK。`drivers/clk/qcom/clk-rpmh.c`：sm8250使用bi_tcxo_div2，因此GCC源19.2MHz。不能把DTS里的19.2MHz定时器节点当作XO来源。
- `drivers/clk/qcom/gcc-sm8250.c`：wrapper1 S5 RCG=18600，父源TCXO编码0，HID宽5，MND宽16。`clk-rcg2.c`：DFS+14 bit0、8槽+1c+4*i，source8..10、mode12..13；HID0或1均表示XO直通。
- DFS开启时保持原表，只选择已核验的XO直通槽；`spi-geni-qcom.c`及`geni-se.h`证明SE_GENI_CLK_SEL=7c的低3位选择槽。拒绝未知PLL/MND频率。
- 非DFS时若原源不是XO直通，仅更改S5独占RCG为source0/div1/MND bypass，清HW clock control，UPDATE最长500us等待并核验。不会改PLL或共享wrapper。
- `drivers/i2c/busses/i2c-qcom-geni.c`：19.2MHz/400kHz表为div2/high5/low11/cycle22，写M_CLK=21、SCL=502c16并回读。400kHz硬件依据另见`H:/matepad-linux/docs/i2c-touch-bus-400k-20261126.md`及后续IRQ实测。
- 只在协议为I2C且SE idle时执行。遗留busy先走既有cancel/abort确认，再重试初始化。未接受的更新/写回明确停触摸，电源键继续。

新增 `MRR TOUCH_CLOCK` 保存修改前后DFS/root/selector/M_CLK/SCL、选择槽、结果和CMD；`MRR TOUCH_DFS`保存8槽。触摸PID仍必须7382才能读取并上报手指帧。

## 验证状态

ASan/UBSan通过：20000次本机Linux解码差分、slot/抬手/FIFO/超时与PON测试；新增8个DFS槽选择、未知源拒绝、RCG UPDATE成功/超时/已有更新、SCL写回失败、busy先恢复，以及r26现场M_CLK11/SCL0初始化回归。

完整内核、原版HID ABI、预链接、payload/FAT回读与15项checker通过。预链接kernel SHA256 `188878b540c478ec36217f1ab7280508a69308756a7b8d90b0feddf2472ab592`，最终kernel `f200033d9c3c35899fe9cb979bb8fb163eca8d5e913269300e57dcdfd4db21e6`。

镜像`H:/matepad-linux/out/ipados-r1/payload-mrr-w29-touch-clock-r27.img`，208MiB，SHA256 `e6328e576b66d399edaf0c4c2fdce7350fee859381a3d9d6a7d62bfca1ded7a3`。args656字节，ADT仅random-seed变化，EFI/Data/trustcache与r24一致；新增时钟诊断与强符号已从FAT内核回读核验。

2026-12-04 01:26用户回复fastboot就绪后核验UDT6R21714000933/kona/preload0x57800000与镜像SHA，仅flash preload：Sending4.594s/Writing1.172s均OKAY，退出0；reboot OKAY。fastboot内部尝试fetch super不被固件支持，不是对super写入，preload写入成功。采集`.scratch/mrr-live-20261204-012602/`，实机待验收。

保留r24 Data 8GiB逻辑/1GiB常驻预算、双背光、USB、EFI及trustcache；只允许刷preload。未添加PMIC写、reset脉冲、触摸固件更新、假输入或禁服务。

## 实机结果及 r28

r27 USB已确认 `dfs=21 root=100000 slot=0 after=100000/0/21/502c16 result=0`，DFS槽表`1 2601 2601 2601 2601 605 0 0`；触摸prepare通过。20次PID事务均超时（没有错误IRQ），cancel能确认，最终停止触摸，HID服务和电源键继续。尚未读取PID，触摸仍不可用。r27尝试计数只计成功事务，日志tries0不能再解读为没发命令，r28同步修正失败尝试计数。

r28对照本机`geni_se_init`补RX_RFR_WATERMARK(814)，取SE_HW_PARAM_0(e24) bits21:16的FIFO深度，接受2..32并回读；RX watermark仍为1以及时取走分批数据。补`geni_se_io_init`中DMA_GENERAL_CFG(e30)低4位本SE clock gating，不启用DMA。r27缺少RFR可能阻塞接收，但未保存失败phase/IOS，不能把推测写成已证明根因。

r28保存超时前phase、累计IRQ、当前IRQ、GENI_STATUS/IOS、TX/RX水位、CMD、M_CLK、RFR、错误与IRQ_ENABLE；读取GPIO36..39的CFG/IN_OUT，不写复位或PMIC。ASan/UBSan新增无深度/写回失败拒绝、接收阶段超时快照验证通过。完整构建及实机待验收。

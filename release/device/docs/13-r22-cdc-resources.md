# r22：已枚举后的 CDC 数据端点

## 实机输入与来源

r21照片 `1796310718634.jpg`（约282秒）显示 MRR init=12/error=0、afterOff=0、
USB phase=3/error=0/qcom=0/core=0/domain=0/8。Windows COM31 枚举正常。
两轮25秒只读采集均0字节；显式切换DTR也无数据。不能称日志传输已成功。
COPY仍为6，SpringBoard/backboardd存在，watchdogd及privacyaccountingd信号5、
cryptexd信号6/ns18；没有abort文本，尚不能认定这些是停帧根因。

本机 `/home/whyyds/matepad-linux-kernel/drivers/usb/dwc3/ep0.c:640` 的
dwc3_ep0_set_config 在 SET_CONFIGURATION 时调用 dwc3_gadget_start_config(dwc,2)。
同树gadget.c:543明确resource index 0重置所有分配，2仅重置非控制端点。
旧CDC在初始化时一次配置全部端点，收到SET_CONFIGURATION时只改DALEPENA。
本轮修正该生命周期差异，不将其未经实机验证称为0字节的确定根因。

## 实现

- 初始化只配置EP0 OUT/IN；CONNECTDONE只更新控制端点。
- SET_CONFIGURATION先停止旧非控制DMA，禁用非控制端点，发DEPSTARTCFG(index2)，
  按协商速度初始化notify/bulk OUT/bulk IN并分配资源，全部成功后才设置configured和DALEPENA。
- 保留私有DMA域、本机r21时钟/UTMI/PHY初始化、r20背光；不新增硬件常量或FIFO写入。
- 状态显示CDC configured/DTR/active、IN长度、已完成字节、原始FIFO0/1/2和clock-off mask；
  QBUF显示accepted/replayed/pending/transport/lost/RX/control。FIFO只读来自既有DWC3寄存器定义。
- 开启qcom-usb-ctl供HELLO/PING/STATUS，QUD_PSCI_SMC_RESET仍为0、不安装复位hook。
  主机脚本仅允许三个查询动词，不发送REBOOT。

## 验证

39项模块检查通过（ASan/UBSan），新增资源epoch/分配约束、HS/FS、重复配置、分配失败拒绝，
以及真实已完成TX字节计数；报告 `.cache/mrr-r22-usb-models/check-report.json`。
独立模块构建与导入审计通过，完整内核构建/预链接通过。
XNU fixture工具新增显式前置patch和unit选择，仍从锁定原始revision构造，记录前置文件SHA；
本次仅将真实zzz-boot-progress.patch的pe_kprintf.c部分作为前置，其他5单元用原始文件。
20项XNU集成检查通过（开启/关闭、hook解析、回滚、冲突拒绝），报告
`.cache/mrr-r22-usb-xnu-2/xnu-check-report.json`；r21的旧失败记录不改写。

最终镜像 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-cdc-r22.img`，218103808字节，
SHA256 `8e86902d0ad67530968de26c403e301aac8f0683920d79881bde51bdd680e78f`。
回读与r21对比通过：EFI/seed/trustcache相同，ADT仅random-seed；参数仅r22标签和ctl=1变化，
共617字节；新CDC/QBUF文本及真实强符号存在，无EFI/Boot。
bsd_init.o在公共status头文件变更后重新构建，避免结构尺寸不匹配；构建树Dwc3.c哈希匹配。
## 刷入与数据链路验收

2026-12-03 23:24北京时间，设备UDT6R21714000933，product=kona，preload=0x57800000。
仅刷preload，Sending4.577s/Writing1.104s均OKAY、退出0，reboot OKAY。
fastboot自动只读fetch super不支持，不影响preload写入，未写super或其他分区。

COM31再次枚举OK。Windows `.scratch/capture-r22-usb.py` 捕获7944原始字节，
SHA256 `ee7e8a078fa37111709acf9949ebc2349f7ef9588a0f1458471abb1d2c2ddb51`，
位于 `.scratch/r22-usb-20261203-232434/`，包含raw.bin、console.txt、metadata.json和枚举记录。
HELLO/PING/STATUS均收到CRC有效的OK回复，同一session，sequence 0/1/2。
STATUS：usb3 er0 rx48 rxo0 tx0 bp0 bo0 poll12210 ev1 gen1 rej0。
原始启动日志证明 `QCOM USB WORKER active cpu=0 period_ms=5 buffer=4194304`，
`QCOM USB CONTROL active hook=0`，模块没有接管复位hook。
至此实机枚举、内核日志发送、查询收发通过；未测重启命令、压力、截图或睡眠恢复。

采集含XNU内存初始化、corecrypto全部自检通过、IOKit初始化等；
`vm_swap_create_file failed @ 28 secs` 单独一行不足以解释停帧，当前Data种子/交换文件限制
仍需结合具体errno和用户空间日志。采集开始晚于部分启动输出，不是完整启动日志。
尚未取得r22屏幕反馈，不能把r21照片的COPY=6当作r22结果，也不能宣称已进入锁屏。

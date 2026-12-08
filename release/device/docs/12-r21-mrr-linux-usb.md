# r21：MRR-W29 本机 Linux USB2 初始化路径

## 来源

采用本机consolidated-v12，不采用MatePad 11的USB板级算法。
最终DTB `E:/matepad-linux-build/arch-flash-consolidated-v12-usb-dual-probe60/_work/board.dtb`
SHA256 `6f6c6a4cc495f4eddff56a776584745f8671bd48994b9459a34ee67306ff7db1`，已重新校验。
实机记录在 `H:/matepad-linux/logs/v12-first-boot-focused.txt` 和 `v12-dual-role-capabilities.txt`，
证明configured/high-speed、device/sink与显示同时工作。
完整DTB资源表在Windows项目 `roadmap/r21_mrr_linux_usb_reference.md`。

硬件事实来自 `/home/whyyds/matepad-linux-kernel`：

- `drivers/clk/qcom/gcc-sm8250.c`：GCC 0x100000，USB GDSC 0xf004/BCR 0xf000，
  六个分支0xf07c/0xf010/0xf080/0xf018/0xf01c/0x8c010；最后一项确为SEC_CLKREF_EN。
  USB master RCG 0xf020，200MHz选择GPLL0_MAIN / 3（parent1、HID5）；UTMI RCG 0xf038，
  19.2MHz选择XO / 1（parent0、HID1）；0xf050只读postdiv；HS PHY reset 0x12000。
- `drivers/clk/qcom/clk-rcg2.c`：CFG SRC/DIV/MODE/HW_CLK_CTRL字段及UPDATE命令。
- `drivers/clk/qcom/clk-alpha-pll.c/.h`：GPLL0使用LUCID/TRION，MODE+0的LOCK bit31、
  L+4、ALPHA+0x40（16位）。以19.2MHz*(31+0x4000/65536)=600MHz核对父时钟；
  不写PLL。实机数值需通过r21状态验证，不符即拒绝而不是假定正确。
- `drivers/usb/dwc3/dwc3-qcom-legacy.c:517`：QSCRATCH+8（0xa6f8808）先置bit8，
  等100–1000us，置bit0/bit3，等100–1000us，清bit8；使用100us。
  同文件probe执行块复位、时钟启用后再注册DWC3。
- `drivers/phy/qualcomm/phy-qcom-snps-femto-v2.c:386`：0x88e3000独立HS PHY的
  POR、FSEL、PLLBTUNE、REFCLK、VBUS、VREGBYPASS、SUSPEND_N、SLEEPM、SIDDQ顺序。
  最终DT无调参覆盖，保留PHY trim字段。

## 实现与边界

`soc/MrrUsb2.h`是实际被native adapter和宿主测试共同使用的板级算法。
仅Sm8250Mrr启用。先检查GDSC仍上电且无自动塌陷、GPLL0锁定与600MHz、只读postdiv=0，
然后在打开任何USB分支之前断言USB30_PRIM_BCR，避免旧USB DMA随时钟恢复。
在块复位期间设置USB专属RCG并启用六路分支，释放后有界等待CLK_OFF清除。
完成UTMI选择、核心ID/停止状态检查与DEVICE选择、HS PHY复位及寄存器初始化，
确认DSTS halted后才进入原有私有转换DMA域和CDC初始化。

GCC/PHY写入由独立回调限制到精确寄存器和位掩码，普通CDC回调仍无GCC写权限。
不修改全局SMMU、不增加identity/BYPASS fallback，不改PMIC充电/OTG输出。
初始化失败在触碰过块复位后尽量保持USB块复位，保存原始失败点；不主动重启平板。
若CDC已开始初始化，沿用原有有界停止与租约保留规则。

**模拟电源与RPMh XO投票仍沿用固件保留状态。**本版未移植L5A/L12A/L2A的regulator
与RPMh框架，不宣称完全冷启动，也不把PHY寄存器读回等同于实际USB链路成功。
CLK_OFF错误可由这版真正启用时钟处理；后续若供电前提不满足，需沿本机Linux电源路径修复。

阶段：1=GDSC，2=PLL/postdiv，3=assert reset，4=RCG，5=六路clock vote，6=release/clock ready，
7=UTMI/PIPE，8=核心/role，9=HS PHY reset，10=PHY配置，11=halted，12=板级初始化完成。
错误：0=无，1=读失败，2=写失败，3=读回不符，4=电源前提，5=PLL，6=postdiv，7=超时，8=核心状态。
flags bit0=已尝试USB块复位，bit1=失败后保持复位成功，bit2=保持复位失败。
状态页保留USB phase/error/domain，同时增加MRR init阶段与失败地址/期望/读回，以及六路初始CBCR。
ACTIVE文字改为core running，不再把核心已启动误称为主机已枚举。

## 验证

`tests/test_mrr_usb2.c`使用生产算法，检查旧DMA先停止再开时钟、所有读写故障注入、
不支持的电源/PLL/postdiv、时钟/RCG有界超时、保留无关位与失败后保持块复位。
首轮ASan/UBSan通过：88个读失败点、33个写失败点及超时场景。
模块矩阵含MRR profile，39项检查全部通过；报告在
`/home/whyyds/ipados-research/.cache/mrr-r21-usb-models-4/check-report.json`。
独立模块构建与导入审计、真实完整XNU构建及预链接通过。构建树MrrUsb2.h、native adapter
与设备仓SHA256一致；实际链接归档含 `_mrr_usb_restart`。
`check_xnu.py --profile darwin23` 未通过：从原始XNU生成的fixture缺少boot-progress前置补丁，
`pe_kprintf.c:59`冲突。未取消生产补丁前置条件，也未把实际构建成功当作该检查通过。
日志分别为 `mrr-r21-usb-models-4.log`、`mrr-r21-usb-module.log`、
`mrr-r21-usb-xnu.log`、`mrr-r21-usb-build.log`，位于 `/home/whyyds/ipados-research/`。

最终payload工具未自动包含两份EFI，FAT回读拦截后从已验证r20原样提取补齐。
最终镜像 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-linux-usb-r21.img`，208 MiB，
SHA256 `bbf21bdc7119126ada9c7d2999828f2f074aca2ef65cbad5fc0604ff887596cb`。
Windows `.scratch/verify-r21.py`通过：EFI/seed/trustcache保持r20内容，ADT仅随机seed变化，
启动参数仅更新r21标签，强符号和新状态文本存在，无EFI/Boot；Windows重算哈希一致。

2026-12-03 23:06北京时间仅刷设备UDT6R21714000933的preload：Sending 4.583s、Writing 0.999s
均OKAY，退出0，reboot OKAY。自动只读fetch super报unknown command未影响preload写入。
刷写日志在Windows项目 `.scratch/r21-fastboot-flash.log` 与 `r21-fastboot-reboot.log`。
23:07至23:09 Windows实际识别COM31，VID1209/PID316D、序列MRRXNUUSBDEBUG，状态OK，
本轮USB枚举通过。串口打开成功，25秒只读采集0字节；未启用qcom-usb-ctl，未发送控制命令。
不能据此宣称日志收发或显示停帧已解决。证据在Windows项目
`.scratch/r21-usb-20261203-230858/`（windows-enumeration.json、raw.bin、metadata.json）。
实机双背光已通过r20验收，源码保持不变。

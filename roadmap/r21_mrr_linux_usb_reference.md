# MRR-W29 USB：以本机 Linux 验收链为准

2026-12-03。用户明确要求参考上一级本机 Linux 项目，不再把 MatePad 11 的同一模块作为修复依据。
本文是实际源码与镜像核对结果，不是新版本已实现或已刷入的声明。

## 已验收输入

- `H:/matepad-linux/docs/consolidated-v12-usb-20261130.md`：consolidated-v12 已装机，
  用户确认 USB 修复，COM27、UDC configured/high-speed、device/sink 与 DSI/Plasma 同时正常。
- `H:/matepad-linux/logs/v12-first-boot-focused.txt` 与 `v12-dual-role-capabilities.txt`：
  原始运行记录包含 configured、high-speed、device、sink。
- 实际DTB：`E:/matepad-linux-build/arch-flash-consolidated-v12-usb-dual-probe60/_work/board.dtb`。
  本轮重新计算并断言SHA256为 `6f6c6a4cc495f4eddff56a776584745f8671bd48994b9459a34ee67306ff7db1`。
  只读反编译副本在本项目 `.scratch/linux-v12-verified.dts`。
- 实际Linux源码：WSL `/home/whyyds/matepad-linux-kernel`，v12运行版本
  `7.2.0-g9814fb2a88ea-dirty`。本地源码有历史修改，不能仅凭commit认定所有文件与运行镜像逐字节对应；
  这里结合构建脚本、最终DTB与运行记录确认采用的配置和驱动路径。

历史来源有先后差异：USB9曾试验QMP/USB3；最终consolidated-v12保留的是
consolidated-v10的USB2 DT。不要把USB9中间方案误当当前最终配置。

## 从最终 DTB 回读的资源

| 项目 | 本机值 / 来源 |
| --- | --- |
| wrapper | `/soc@0/usb@a6f8800`，MMIO `0x0a6f8800 + 0x400` |
| DWC3 | `0x0a600000 + 0xcd00`，`snps,dwc3` |
| USB时钟 | cfg_noc/core/iface/sleep/mock_utmi/xo，共6路 |
| 时钟ID | GCC 14/173/7/178/175/190，按上述顺序 |
| 时钟频率 | mock_utmi=19,200,000，master=200,000,000 Hz |
| wrapper reset | GCC reset ID34，USB30_PRIM_BCR，GCC+0xf000 |
| USB2 PHY | `0x088e3000 + 0x400`，`qcom,sm8250-usb-hs-phy` / `qcom,usb-snps-hs-7nm-phy` |
| PHY reset | GCC reset ID27，QUSB2PHY_PRIM_BCR |
| PHY电源 | vdda-pll→L5A 0.88V；vdda18→L12A 1.8V；vdda33→L2A 3.1V，按最终DTB的phandle追踪 |
| PHY选择 | 仅usb2-phy，`maximum-speed=high-speed` |
| PIPE替代 | wrapper存在布尔属性 `qcom,select-utmi-as-pipe-clk` |
| 角色 | DT为otg、usb-role-switch、默认peripheral；接电脑实测device/sink |

GCC偏移来自同一Linux树 `drivers/clk/qcom/gcc-sm8250.c`：
cfg_noc=0xf07c（1201行），core=0xf010（2976行），iface=0xf080（1111行），
sleep=0xf018（3012行），mock_utmi=0xf01c（2994行），xo=0x8c010（3123行）。
**xo的符号确实是GCC_USB3_SEC_CLKREF_EN**，即使控制器为primary也不能擅自“纠正”为别的值；
这是最终DTB ID190和本机Linux源码共同给出的连接。

## 已证实缺失的实现

1. r20在QcomUsbInspectInherited中只要求master/sleep/mock_utmi已开启，且没有执行
   `dwc3_qcom_clk_init`对应的六路时钟启用及父时钟设置。实机qcom=3说明至少一个必需分支未运行。
   原始CBCR值尚未取得，不能指定是哪一路，也不能把UTMI选择缺失等同于当前err6的唯一原因。
2. `drivers/usb/dwc3/dwc3-qcom-legacy.c:517`的UTMI替代流程在当前XNU模块不存在：
   QSCRATCH_GENERAL_CFG=wrapper+0x08=`0x0a6f8808`，先置bit8，等100–1000us，
   再置bit0/bit3，等100–1000us，最后清bit8，保留其余位。
   本机历史 `docs/recovery-audit-2026-11-10.md` 的v9/v10记录证明：
   缺少此属性时ep0out命令不完成；补上后枚举COM26并持续configured/high-speed。
3. `drivers/phy/qualcomm/phy-qcom-snps-femto-v2.c:386`的真实PHY初始化包括三路供电、
   ref时钟、PHY复位、POR、参考频率选择、VBUS有效值、板级调参、退出SIDDQ等。
   当前XNU仅处理DWC3的GUSB2PHYCFG，不等于已初始化独立的0x088e3000 PHY。
4. Linux wrapper probe（dwc3-qcom-legacy.c:732起）执行reset、clock init、UTMI选择后再注册核心。
   XNU需显式解决旧DMA停止、核心角色及私有转换域安装的顺序；不能只复制时钟写入或取消检查。

## 本机连接约束

`docs/usb7-board-charger-and-boot-20261125.md`和`usb9-usb3-mmio-and-board-id-20261125.md`
记录MRR的RT8979、外部boost/OTG路径。USB调试接电脑保持device/sink；不得照参考板启用
FSA4480、PMIC APSD竞争检测或OTG升压/GPIO100输出。USB2路径不需要扩展到QMP/USB3。

## r21 实现与刷入结果（2026-12-03 23:06 北京时间）

已实现本机专用 `soc/MrrUsb2.h`：先停止旧 USB DMA（块复位），再配置两个 USB RCG、
开启六路时钟、切换 UTMI、设 DEVICE、独立 HS PHY 复位和配置，最后进入私有 DMA 域与 CDC。
失败保留寄存器地址/期望/读回并尽量保持 USB 块复位，不引入整机自动复位探针。
背光保留已验收 r20；PHY 模拟电源和 RPMh XO 仍继承固件，不宣称完全冷启动。

- 39 项模块检查通过，包含生产算法的 88 个读失败点、33 个写失败点及 ASan/UBSan。
- 模块构建、导入审计、完整 XNU 编译与预链接通过；构建树与设备仓关键源码哈希一致，实际归档含 `_mrr_usb_restart`。
- `check_xnu.py --profile darwin23` 未通过：原始 fixture 缺少 boot-progress 前置补丁，`pe_kprintf.c:59` 补丁冲突；完整实际内核构建成功不等于此检查通过。
- payload 工具未带入 EFI 文件；回读检查拦截后，从 r20 提取原样 `UNIXNU.EFI` 与 `DarwinBoot.efi` 补齐。
- 最终镜像 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-linux-usb-r21.img`，218103808 字节；SHA256 `bbf21bdc7119126ada9c7d2999828f2f074aca2ef65cbad5fc0604ff887596cb`。
- `.scratch/verify-r21.py` FAT 回读通过：EFI、Data seed、trustcache 与 r20 相同，ADT 仅 random-seed 变化；参数仅版本标签更新（602 字节）；真实强符号与新状态文本存在，无 `EFI/Boot`。
- 设备 `UDT6R21714000933`，product=kona，preload=0x57800000。仅写 preload，Sending 4.583s / Writing 0.999s 均 OKAY，退出码 0；reboot OKAY，23:06:49 已返回。
- fastboot 的自动只读 fetch super 不受支持，但 preload 发送/写入成功；没有写 super。
- 日志 `.scratch/r21-fastboot-flash.log`、`.scratch/r21-fastboot-reboot.log`；镜像旁 `.img.verified.json` 是打包校验报告，不是实机验收报告。

## 实机 USB 枚举结果

23:07 起 Windows 识别 `USB 串行设备 (COM31)`，状态 OK，实例
`USB\VID_1209&PID_316D\MRRXNUUSBDEBUG`，23:09 仍存在；本轮 USB 枚举通过。
原有 HS08 的 VID0000/PID0002 未知设备仍在，是另一实例，不应将其当作本平板枚举失败。
`.scratch/capture-r21-usb.py` 按 VID/PID/序列唯一匹配后打开串口，25 秒只读采集得到 0 字节，
无串口异常，未发送控制/复位命令；当前启动参数未启用控制模式。
证据保存在 `.scratch/r21-usb-20261203-230858/`：Windows 枚举、原始数据及采集元数据。
枚举成功不代表日志或屏幕停帧问题解决，需读取状态页 USB phase/error/polls/tx/rx。
新状态页 `MRR USB init` 的 12 表示板级初始化完成；仍需照片核对实际阶段与数据计数。

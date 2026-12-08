# r32：A650 命令启动、scanout 写合并、菜单按键

2026-12-04。用户实测 r31 菜单键仍无效且有报错，要求继续同时修 GPU。

## r31 实机结果

只刷 preload 后 USB 持续180秒，采集在 Windows项目 `.scratch/mrr-live-20261204-092057/`，156106 bytes，raw SHA256 `896290cf97bea6d7c727bef36a5dd1c6defca9cd9b674d3159bbf5e094cb2dbd`。HELLO及5次STATUS成功，无采集断线。GPU `mode=3 start=0 step=99`、`MAP have=7f want=7f`、`cx1 clocks1`、SMMU读取成功。触摸reports3558/errors0，SpringBoard/backboardd存在。watchdogd仍有SIGTRAP，尚不能认为整机稳定。

显示6次成功copy/retire，最后/平均/最长复制耗时30097/30595/31706微秒，每帧16384000字节。这仅是copy时间，不能直接换算UI帧率。

## GPU 与显示修正

- `pipa-gpu=9`：在r31前置供电/时钟已实测基础上尝试GMU clocks、固件/HFI、GX与首个CP写标记；每步仍检查前置条件。没有打开mode12 Metal，也没有把命令执行等同于系统合成加速。
- MRR Linux `arch/arm64/boot/dts/qcom/sm8250.dtsi` 的GMU reg/PDC、GPU `<0 0x401>`和GMU `<5 0x400>`路由与端口一致；`H:/matepad-linux/docs/gpu-v23-validation.md`记录本机GMU v2.1.8与8个CP_NOP fence。GMU `df79fa84...`、SQE v1.12 `c863ceac...`、Huawei zap `d6eb2bed...` 均匹配本机manifest。生成器原先残留的Samsung/SM-T970文案已纠正，固件数组字节未变。
- 删除参考端口在GMU上下文创建前对SMR5/sCR0的探索性写入及apps-SMMU探测；只保留空闲FAULT路由规范化。`pipa-ddr-vote=0`禁止参考机DDR投票。
- `fb-wc=1`：主仓 `drivers/GopFramebuffer/NativeLegacyDisplay.cpp` 为GOP RAM framebuffer选择`kIOMapWriteCombineCache`，失败回退原device mapping；所有其他设备默认不变。依据本机Linux `drivers/video/fbdev/simplefb.c` 的`ioremap_wc`。显示寄存器映射不变；`MRR SCANOUT`记录requested/actual，`MRR PERF`继续计时。是否改善速度需真机验证。

## 菜单按键

1. r31只DisconnectController，旧句柄的DevicePath仍存在。EDK2 `MdeModulePkg/Core/Dxe/Hand/Handle.c:CoreInstallMultipleProtocolInterfaces`对重复路径返回EFI_ALREADY_STARTED。r32给payload输入独立GUID末字节d9，旧d8仅用于精确断开。mock模拟保留旧路径并拒绝重复安装。
2. 纠正r30/r31文档的“厂商GPIO协议一基编号”断言：公开`/home/whyyds/mrr-pmic-headers/EFIPmicGpio.h`中EFI_PM_GPIO_1从0开始，所以公共协议GPIO6=5。现有`edk2-msm/Platform/EFI_Binaries/Drivers/sm8250/PmicDxe/PmicDxe.efi`静态检查没有找到`9ae91844-ef7d-49ca-9034-0822fb1a5d93`，不能继续依赖它。此处是LLVM和字节检查证据，不是REA输出，也不证明运行中绝无其他协议提供者。
3. payload新增`MrrButtonsSpmi.h`，按本机Linux v5 observer路径读键：core0xc440000、owners0xc40a000、observer0xe600000、EE0，动态匹配APID。PON `0x0810` bit0=power、bit1=vol-down；GPIO6 `0xc510` bit0 active-low=vol-up。依据MRR common.dtsi、pm8150.dtsi、spmi-pmic-arb.c、pm8941-pwrkey.c、pinctrl-spmi-gpio.c。UEFI现有AOSS MMIO范围0xb000000..0xeffffff覆盖这些窗口；r31 XNU实际PON version50010000/apid13/reads7759/errors0支持该路径。
4. 仅发observer EXT_READL，绝无PMIC寄存器写；最多200次1us等待，超时后该通道停用，不覆盖在途命令。失败采样保留原按键状态。没有有效observer时保留公共协议fallback；GPIO fallback参数恢复enum5。
5. AARCH64/QEMU测试包含三键、按住不连发、错误读保持、200次超时、不复用超时通道、旧驱动精确断开、重复设备路径拒绝、断开失败中止。模拟通过不等于实机通过。

## 构建与待验收

仍使用本轮`out-r30-fresh`和稳定Data seed，未用E盘旧缓存。完整XNU/预链接/payload构建通过，prelink SHA256 `deaa3296d02337daf582f25f720312534f564a3306605104ee99201b76d4f380`。脚本`.scratch/finalize-r32.py`负责最终逐项回读。按键EFI独立AARCH64构建，`[[driver]] connect=false`，菜单10秒。

目标 `H:/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-keys-r32.img`，只允许刷preload。早期未含SPMI的r32封装已另存为`r32-pre-spmi-unflashed`，不用于刷机。最终哈希见相邻verified.json。待实机检查菜单输入/loaded计数、GMU/CP行、cache_actual、copy耗时、触摸与持续稳定性。

最终镜像SHA256 `9c43ea28c368143ac500cba01aef68003b686495093acb1a2f9cca301ba5a850`，按键EFI `6974a29ddbcab0c7e3367d64577c691bbeac9cf7f21a8258eb650668a10368ea`，回读与15项porting检查通过。09:41用户确认fastboot后，只刷UDT6R21714000933的preload，Sending4.556s/Writing1.114s均OKAY，随后reboot OKAY。日志`.scratch/r32-fastboot-flash.json`；USB采集`.scratch/mrr-live-20261204-094113/`，结果待收集。

## 最终实机结果

采集180秒完成，raw 218147 bytes、SHA256 `c1ee63872e289cdc048a5820ec1c79061138374907bd10dcfc547392ab933938`。HELLO和5次STATUS均OK，采集期间无断线。GMU固件/HFI启动成功：LOAD status0/phase8/blocks16/version20010008，HFI error0/transport0。GX on，GPUCTX status0/routes4，CP step7/fence0/1/write0，CPU回读marker `a6500c0d`，rptr=wptr=1b，hwfault=0。FSR `0x400`是FORMAT位；Linux arm-smmu.h的FSR_FAULT不含它，不能据此判定GPU地址转换故障。

SCANOUT requested=actual=400，6次copy/retire，last/mean/max=29642/30000/30586 us，16384000 bytes：写合并未显著改善复制时间。触摸PID7382/stage4，reports25/errors0，SpringBoard/backboardd出现，watchdogd仍有SIGTRAP。模式9尚无Metal/系统图形加速。用户明确反馈菜单按键“仍无效，已自动启动”。

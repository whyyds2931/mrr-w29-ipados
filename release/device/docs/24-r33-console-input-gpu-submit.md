# r33：控制台输入接入与本机 GPU 提交

2026-12-04，接续r32真实CP命令成功、菜单键仍无效的结果。

## 确定的按键接入错误

`H:/matepad-linux/edk2-src/MrrButtonsDxe.c`原先手写的ConsoleInDevice GUID为`d3b36f2c-d551-11d4-9a46-0090273fc14d`，实际是ConsoleOutDevice。EDK2 `MdeModulePkg/MdeModulePkg.dec`及`Include/Guid/ConsoleInDevice.h`明确输入标记是`d3b36f2b-...`。`ConSplitterDxe/ConSplitter.c`的输入Supported/Start以该输入标记作为接入条件；即使SimpleTextIn和SPMI采样正确，错误标记仍阻断输入接入。

改为包含标准头、使用`gEfiConsoleInDeviceGuid`，INF声明MdeModulePkg和该GUID，不再手工抄数值。AARCH64模拟现在检查实际安装的协议列表，只有标准输入GUID可让模拟ConSplitter接入，覆盖原来漏掉的绑定边界。固件和preload两种编译变体均测试；仅preload版本用于本轮刷写，boot不变。软件测试通过不等于物理按键已验收。

## GPU本机参数与推进

r32实际到达GMU/HFI、GX和CP标记回读，允许继续安全切换、中断、用户客户端提交。检查发现旧参考源码的zap物理区域仍是Samsung的`0x9031a000+0x2000`；该路径在r32 mode9未执行。r33改为本机Linux `sm8250-huawei-mrr-w29-common.dtsi: &gpu_mem`的`0x8681a000+0x4000`，no-map来自sm8250.dtsi。Huawei固件实际对齐需求仅0x1000，见上一级`docs/gpu-v23-validation.md`；保留现有XNU managed-memory重叠拒绝及ELF尺寸检查。

选择`pipa-gpu=11`：前置初始化成功后才加载本机zap（PAS13），退出secure模式，接入Linux SPI300（GIC INTID332），发布NativeAdreno用户客户端并做两轮BO/IB/fence/关闭自检。`pipa-ddr-vote=0`保留，Metal模式12仍未接通，因此不能承诺解决系统UI卡顿。硬件阶段失败会停止后续阶段并记录状态。

## 菜单错误转入USB

`mrr-uefi-diag=1`让UniXNU在启动前附加本轮UEFI数量、注入成功/失败数量及首条配置/注入错误。错误截到80字符，非字母数字/短横/句点/冒号转换成下划线，避免生成额外参数。追加后含终止符最多1000字符，超限或分配失败保留原参数。XNU每5秒输出`MRR UEFI active,loaded,failed=... error=...`，无需再仅靠菜单照片判断加载错误。此计数不等于GPU驱动或iPadOS驱动数量。

## 构建与验证

沿用本轮`out-r30-fresh`源和原版21H461 kernelcache，不使用E盘旧平台缓存。目标为`payload-mrr-w29-a650-keys-r33.img`；完整构建、最终FAT回读和实机结果完成后补录。只允许刷preload。

完整kernel/package/payload构建已成功（`.scratch/build-r33.sh`、`r33-build.log`），两种按键变体模拟测试通过，porting checker的15项通过。最终FAT回读脚本`.scratch/finalize-r33.py`核验内核、ADT身份、trustcache、Data seed、三份AARCH64 EFI、菜单配置和bootargs长度；额外确认按键EFI包含标准输入GUID且不含原错误输出GUID，并确认菜单错误参数字符串已进入新UniXNU EFI。208MiB最终镜像SHA256：`30a3a8b3e34d54d9c0e42830d9410743fcf0aa28dfc425584dc6c02f7dae34ab`。

- Payload kernel：`bec4f2995e5b679ca252eb3a485c7ba033bb7d3fde9cd9b05287e9fb26699440`
- Prelink kernel：`a15cd791760534804f7a6c67e851ccb355106f610d3cae4d904b43f2697ab765`
- UniXNU EFI：`f270e93a801836a7b42f0ecec6af9dac2e9c9b884abdb5529e5d8b18ed998ee9`
- Keys EFI：`167f5808dd12060eca614e84458d33f0ddd1b63b11b517bf996e0cc8f304fb1f`

尚未刷入/实机验证。当前fastboot及串口均未枚举，需用户手动重新进入fastboot；`.scratch/flash-r33.py`核验序列号、product、preload容量和镜像哈希后仅写preload。

## 12:45 实机验证

用户重新进入fastboot后，核验UDT6R21714000933/kona/preload0x57800000及镜像SHA256，只刷preload：Sending4.562s、Writing0.865s均OKAY，reboot OKAY。刷写记录`.scratch/r33-fastboot-flash.json`。用户明确反馈“音量键、电源键均正常，已启动”，菜单输入问题已实机验收。

USB采集`.scratch/mrr-live-20261204-124501/`：`MRR UEFI active,loaded,failed=24,1,0 error=none`，与输入成功一致。GPU mode11/start0/step99：ZAP init/mem/auth均0、span1000、secure0；IRQ attach0/count1>2/NOP fence1；PUBLISH ok/两轮4与4；LIVE sub3/3/timeouts0/poisoned0、uc2/2。至t112显示copy2/retired2，完整180秒采集仍进行中。此结果证明内核提交链路，尚不是Metal合成或UI加速。

后续Metal检查的新线索：r33 `kernel/kernel.json`确实包含原版IOGPUFamily，记录的text SHA256为`d372b021ff816aaf6f2e3ca991d0f88d2322af0e06e6bb739740f5d6d5f23b35`，与主仓`scripts/data/ioaccelerator-base-abi.json`一致。因此此前构建脚本以“无IOAcceleratorFamily2”为由跳过所有加速器的注释不能作为缺少IOAcceleratorES的充分证据；应核验原版IOGPUFamily内父类、ABI绑定和用户态插件，而不是直接启用未经验证的地址。

180秒采集于12:48:35完成，236293 bytes，raw SHA256 `6ec2a584ded10936b3572cc6616e40f707a74cf5675731f6e0d16496776ab03a`；HELLO和5次STATUS均OK，无采集错误/断线。最后GPU仍sub3/3、timeout0/poisoned0。显示copy=retired=5、last/mean/max=30098/30262/30639us，每帧16384000bytes，无提速证据。触摸初始化stage4/PID7382/service1/errors0，但reports0：这次采集未见触摸上报，尚未收到用户点按反馈，不据此宣称触摸交互已复验或驱动损坏。watchdogd的SIGTRAP仍存在。

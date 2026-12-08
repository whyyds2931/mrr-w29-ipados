# AsahiLinux 研究报告

- 文档仓库：`https://github.com/AsahiLinux/docs`，`main` / `91f1406b16b0cd0d2ff9c08d9f3cabc041b33e47`，提交日期 2026-11-19
- 内核仓库：`https://github.com/AsahiLinux/linux`（存在，未固定 commit）
- GPU 文档/工具仓库：`https://github.com/AsahiLinux/gpu`（存在，未固定 commit）
- 研究日期：2026-11-28
- 定性：**方法论参考，不是代码来源。**

## 1. AsahiLinux 做了什么

AsahiLinux 把 Linux 移植到 Apple Silicon（M1/M2 等）Mac 上。它的工作不是“改一改 DTB”，而是：

- 逆向 Apple 的硬件初始化、PCIe、NVMe、显示控制器、GPU、音频、电源管理；
- 在 Linux 内核里新写平台驱动；
- 把 GPU 的指令流/UAPI 逆向成 Freedreno/Asahi 驱动；
- 用上游内核 + 下游补丁的方式维护，强调可复现和文档化。

对本项目有价值的不是它的代码（Apple Silicon 与 Snapdragon 完全不同），而是它的**研究方法、bring-up 顺序、对“没有文档的硬件”怎么取证**。

## 2. 可借鉴的方法

### 2.1 先建立“最小可观测通道”

Asahi 的 bring-up 顺序通常是：**UART/调试串口 → 存储 → 显示 → 输入 → 网络 → GPU → 电源**。没有日志通道，后面所有失败都只能靠猜。

MRR 已经有 UART/USB CDC 和 SSH，但在 XNU 阶段没有 shell；应尽早把 `QcomXnuUsbDebug`（CDC-ACM）或 UART 日志接进 `DarwinBoot`，否则每次都要“刷机 + 拍照”。

### 2.2 用“寄存器级证据”而不是“相似设备猜测”

Asahi 的文档会记录：哪个寄存器、哪个时钟、哪个电源域、哪个 GPIO，以及“怎么证明它生效”。MRR 的相机/触摸/音频工作已经用了同样方法（`mrr_reg`、`devmem`、I2C 读回）。这套方法可以直接搬到 XNU：**先用 Linux 证明硬件行为，再把同样的序列写成 kext。**

### 2.3 先做“能启动”，再做“能交互”

Asahi 早期也只要求“能启动、能串口”，显示/GPU 是后续阶段。MRR 应同样分阶段：XNU 日志 → 锁屏 → 触摸 → GPU → 音频/网络 → 电源。

### 2.4 上游化与可复现

Asahi 把补丁按“平台/子系统”拆分，强调可复现构建。MRR 的 UniXNU 设备仓库也应把 patch 按“arch / soc / device / component”分层，避免把所有改动塞进一个 patch。

## 3. 不能借鉴的部分

- ❌ **代码**：Apple Silicon 的 CPU、GPU、PCIe、NVMe、显示控制器与 SM8250 不同；Asahi 的驱动不能编译到 XNU。
- ❌ **16 KiB 页假设**：Apple Silicon 常用 16 KiB 页；MRR 的 XNU 用 4 KiB 页（UniXNU `BCM2837` 配置）。
- ❌ **设备树**：Asahi 用 Linux FDT + Apple 的 ADT 转换；MRR 需要自己生成 ADT。
- ❌ **电源管理**：Apple 的 PMGR/PMIC 与 PM8150 完全不同。
- ❌ **GPU 指令流**：Apple GPU 不是 Adreno；Freedreno 的逆向方法可参考，代码不可参考。

## 4. 对 MRR 的具体启示

1. **先把日志通道做出来。** XNU 启动阶段没有 SSH，UART/USB CDC 是唯一可观测手段；这比 GPU 更优先。
2. **用 Linux 侧已经验证的寄存器序列做“金标准”。** 触摸 GT7382、音频 AW88262、Wi-Fi QCA6390 的初始化都可以在 Linux 下用 `devmem`/`i2c` 复现，再把序列搬进 XNU kext。
3. **不要一次移植所有硬件。** 按“启动 → 存储 → 显示 → 输入 → 网络 → GPU → 音频 → 电源”的顺序，每步都有可验收的判据。
4. **把“未确认”写进文档。** Asahi 的文档会明确标“未验证”；MRR 的研究文档也应如此，避免把猜测当结论。

## 5. 结论

AsahiLinux 是“怎么在没有厂商文档的 ARM 平台上做 bring-up”的教科书，但不是“MRR 的驱动库”。MRR 应从它学**取证方法、阶段划分、日志优先、上游化组织**，而不是找可复制的代码。

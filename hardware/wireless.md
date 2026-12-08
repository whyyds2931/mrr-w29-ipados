# MRR-W29 无线（QCA6390 Wi-Fi / 蓝牙）适配研究

- 研究日期：2026-11-28
- 证据：`H:\matepad-linux\docs\arch-real-device-verification.md` §15、`docs\bluetooth-audio-20261125.md`、设备树 `sm8250-huawei-mrr-w29-common.dtsi` 第 222–223、924–948 行；gts7xlwifi README / `feeds.toml`。

## 1. 硬件事实

| 项 | 值 |
| --- | --- |
| Wi-Fi | **Qualcomm QCA6390**，PCIe `pci17cb,1101`（设备树 `wifi@0`） |
| 总线 | PCIe0（`&pcie0`/`&pcie0_phy` 已 enable） |
| 供电 | `qca6390-pmu` 一组 PMU 电源（vddrfacmn/vddaon/vddwlcx/vddwlmx/vddrfa0p8/1p2/1p7/vddpcie0p9/1p8） |
| 蓝牙 | QCA6390 combo，UART（Linux BlueZ 已工作） |
| Linux 状态 | Wi-Fi ath11k 可连；蓝牙 A2DP 实测播放正常 |
| 固件/校准 | 从 Linux 固件路径/厂商包取；`board-2.bin`、`amss.bin` 等 |

## 2. 为什么这是“最高复用优先级”

gts7xlwifi 也是 **QCA6390**，而且已经做到：

- ath11k Wi-Fi 可用；
- QCA6390 蓝牙可用（BlueTool）；
- `hostapd`/`wpa_supplicant` 使用原版服务；
- 相关 PCIe/PMU/GPIO 初始化有实现。

MRR 与 gts 的差异主要在：

- PCIe 端口/电源 GPIO/`WLAN_EN` 引脚；
- 固件/校准文件（必须用 MRR 的，不能用 gts 的）；
- 天线/法规/国家码；
- 蓝牙 UART 引脚/波特率。

## 3. XNU 侧需要做什么

| 工作 | 难度 | 说明 |
| --- | --- | --- |
| PCIe 枚举/链路训练 | 中高 | XNU 的 PCIe host 驱动要识别 QCA6390；gts 有参考 |
| PMU 电源/GPIO | 中 | 设备树有全部 regulator；ADT 要描述 |
| ath11k kext | **高** | 802.11 栈、固件加载、HTC/CE、校准；gts 有实现可移植 |
| 固件/校准 | 中高 | `board-2.bin` 必须从 MRR 的 Linux 固件/厂商包提取 |
| 用户空间 | 中 | iPadOS `wifid` 需要 IOKit 网络接口；gts 有 `NativeWifi` |
| 蓝牙 UART | 中高 | XNU 没有 BlueZ；需要 `NativeBluetooth` + BlueTool |
| 法规/国家码 | 中 | 不同地区功率限制；不能直接抄 gts |

## 4. 分阶段验收

| 阶段 | 目标 | 判据 |
| --- | --- | --- |
| W0 | PCIe 识别 | XNU 日志出现 QCA6390 vendor/device `17cb:1101` |
| W1 | 固件加载 | ath11k 固件加载成功，无 DMA 错误 |
| W2 | 扫描 | 能扫到 SSID 列表 |
| W3 | 连接 | 能连 WPA2/WPA3，拿到 IP |
| W4 | 蓝牙 | `bluetoothd` 能看到控制器，能配对 |
| W5 | 音频 | A2DP 能出声（复用 MRR 的蓝牙音频经验） |

## 5. 主要风险

1. **固件/校准不能跨机**：QCA6390 的 `board-2.bin` 含板级校准；拿 gts 的会功率/频道异常。
2. **PCIe 链路**：MRR 的 `pcie0` 只有一条链路；如果 XNU 的 PCIe host 没初始化，ath11k 根本枚举不到。
3. **电源时序**：QCA6390 的 PMU 多路电源顺序错会不枚举/不稳定。
4. **蓝牙 UART**：XNU 没有现成 UART 蓝牙栈；BlueTool 需要正确的固件/波特率/流控。
5. **iPadOS 网络服务**：`wifid`/`CommCenter` 对 IOKit 接口有要求；dby 直接禁用网络服务，gts 才有实现。

## 6. 结论

无线是 MRR 最“有希望早通”的子系统：**同 QCA6390、同 PCIe、gts 有完整实现**。它应排在“锁屏 + 触摸”之后、“音频/GPU”之前；先让 XNU 枚举到 PCIe 设备，再谈 ath11k kext。固件/校准必须从 MRR 本机取，不能跨机复制。

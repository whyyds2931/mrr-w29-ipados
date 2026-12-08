# 阶段 1：研究与方案（当前阶段）

- 时间：2026-11-28 起
- 目标：把“能不能做”变成“有图纸、有判据、可回滚的实施方案”，不产生任何刷写/分区修改。
- 完成标志：设备仓库骨架、ADT 草稿、UEFI 集成方案、payload/分区方案、法律与工具链清单全部就绪，且通过一次 go/no-go 评审。

## 1. 本阶段要完成的事

### 1.1 建立 MRR 设备仓库骨架

在 `H:\matepad-linux\port\MRR-W29-iPadOS\device\`（或独立 git 仓）建立：

```text
mrr-w29/
├── board.toml
├── porting.toml
├── feeds.toml
├── dts/mrr-w29.dts
├── patches/xnu/series
├── package/
└── drivers/
```

`board.toml` 必须先填实：

- `chip_id`、`board_id`：从 MRR 的 ABL/设备树/厂商包取证；未知就标 TODO，不能猜。
- 内存：8 GB DRAM 基址/大小、GPU/ADSP/TA carveout、runtime 保留区。
- 分区：`patch` 256 MiB、`boot` 96 MiB、`userdata` F2FS、`unixnu` 预留（后续）。
- 显示：OTM1901A 1600×2560、双 DSI 4-lane、60 Hz、RT8555×2。
- 触摸：GT7382 I2C13 0x5d、GPIO38/39、10 点、120 Hz。
- 音频：AW88262 0x30–0x33、Primary TDM 4 slot/32-bit/6.144 MHz。
- 无线：QCA6390 PCIe `17cb:1101`。

### 1.2 ADT 草稿

- 以 Linux DTS 为“地址/中断/时钟来源”，按 Apple ADT 绑定重写；
- 最小节点：`/chosen`、`/cpus`、`/memory`、`/arm-io`（UART/GIC）、`/pci`、`/ufs`；
- 每个节点标注“已确认/未确认”，不把 Linux 属性直接搬；
- 用 `dtc` 做语法检查，不生成可刷镜像。

### 1.3 UEFI 集成方案

- 方案 A：现有 `mrr-w29.dsc/fdf.inc` 加 `UniXNUPkg`/`DarwinBoot`/`ArmDTPlatform`；
- 方案 A'：SimpleInit 从 ESP `StartImage` `UniXNU.efi`；
- 方案 B：Mu-Silicium `mrr-w29Pkg`（后备）；
- 做一次“体积预算表”：FD 7,340,032 B + 新增模块 vs gzip 6,110,000 B 上限；
- 确认 `EFI_DTB_TABLE`、`LoadImage`、`SimpleFileSystem` 在现有固件可用。

### 1.4 payload 与分区方案

- 用 `preload` 1400 MiB 放 payload（208 MiB 卷；2026-11-29 审计后定案），`patch` 的 ESP 保持不动，不碰 userdata；
- 计算 payload 文件清单：`kernel.macho`、kexts、firmware、TrustCache、`unixnu.toml`、ADT；
- 设计 `unixnu` 分区的切分方案（32 GB，从 userdata 尾部），但**本阶段不执行**；
- 写“回滚脚本”：如何从 `patch`/`boot` 恢复 Linux 启动。

### 1.5 法律/工具链

- 确认 iPadOS IPSW 的合法来源与版本（17.7.11，与 UniXNU profile 对齐）；
- 确认 macOS 环境（本机/借用/云 Mac）用于 Data 种子；
- 确认 XNU/UEFI 编译环境（Linux，磁盘 ≥ 50 GB，clang/ld.lld/dtc）；
- 记录所有工具版本/commit。

## 2. 本阶段不做的事

- 不刷 `boot`/`patch`/`recovery`/`userdata`/`super`/`vbmeta`；
- 不改 GPT、不改现有内核/DTB/UEFI；
- 不下载/分发 iPadOS 固件；
- 不切 userdata；
- 不写“能日常使用”的承诺。

## 3. 验收标准

| 项 | 判据 |
| --- | --- |
| 设备仓库 | `board.toml`/`porting.toml`/`feeds.toml` 存在，字段有证据/标 TODO |
| ADT 草稿 | 最小节点齐全，`dtc` 通过，未知项标注 |
| UEFI 方案 | 体积预算有数字；A/A'/B 三方案有取舍 |
| payload | 文件清单/大小估算 ≤ 208 MiB（`preload` 1400 MiB 卷）；分区不碰 userdata |
| 回滚 | 有从 `patch`/`boot` 回 Linux 的步骤 |
| 法律 | IPSW 来源合法；macOS 环境可用 |

## 4. 下一阶段最优先的五项工作

1. **确认 SimpleInit 能否从 ESP 加载 `UniXNU.efi`**（只读实验，不刷机；用现有 UEFI 菜单/ESP 文件）。
2. **做 FD 体积预算**：把 UniXNUPkg/DarwinBoot/ArmDTPlatform 加入 DSC 后，gzip 是否 ≤ 6,110,000 B；不够就裁 SimpleInit。
3. **写 MRR 最小 ADT**：CPU/GIC/UART/内存四类节点，先用 `dtc` 验证，不启动。
4. **确认 GT7382 固件/校准来源**：查 Linux 驱动是否加载固件、从哪个路径、能否提取。
5. **确认 iPadOS 17.7.11 IPSW 的合法来源与 macOS Data 种子环境**；没有这两样，用户空间阶段无法开始。

## 5. 退出条件（Go/No-Go）

进入阶段 2 需要同时满足：

- [ ] UEFI 能加载 `UniXNU.efi`（或明确知道不能，且有方案 B）；
- [ ] FD 体积有可行方案；
- [ ] 最小 ADT 通过语法检查；
- [ ] `preload` 能放 payload 且有整盘回滚件（内容已审计）；
- [ ] IPSW/macOS 环境确认。

任何一项不满足，**停在阶段 1**，不进入刷机/启动实验。

## 6. 结论

阶段 1 的产出不是“跑起来”，而是“知道怎么跑、失败了怎么回去”。**先把不可逆的动作排除，再谈技术突破。**

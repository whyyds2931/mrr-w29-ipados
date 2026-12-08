# MRR-W29 存储与分区研究（iPadOS 根卷的前置条件）

- 研究日期：2026-11-28（2026-11-28 追加离线实测，见 §1.1）
- 证据：`H:\matepad-linux\docs\backup-before-super-flash-20261126.md`、`docs\dualboot-mrr-w29.md`、`docs\linux-storage-validation.md`、`docs\arch-real-device-verification.md`；**离线解析 `H:\matepad-linux\out\backup-20261126\partitions\gpt-sda-head.bin`、`patch.img.gz`**；UniXNU `docs/porting/dual-system-partition.md`、dby/gts 仓库 README。

## 1. 现有分区事实

> 位置以 **4 KiB 扇区** 的 UFS 块号给出（与 `out/gpt4.txt` 一致）；512 B LBA 按 ×8 换算。`out/gpt.txt` 是按 512 B 解析同一张表得到的错误结果，**不要用**。

| 分区 | 位置/大小 | 现状 | iPadOS 相关 |
| --- | --- | --- | --- |
| `boot` | LUN4，sector 67334，96 MiB | Android boot v2，**无 vbmeta**；当前放 BootShim+UEFI FD，可启动 Linux | 可放 BootShim+UniXNU UEFI，**不改** |
| `recovery` | LUN0，sector 146688，96 MiB | Android boot，有 `recovery_vbmeta`；当前是 U-Boot + FIT | 本次不动 |
| `patch` | LUN0 4K 块 `0x2E200`–`0x3E1FF`，**256 MiB** | 前 **64 MiB** 是 FAT32 `MRR_ESP`（实占 29.8 MiB，**空闲仅 33.2 MiB**）；+64 MiB 起是原厂 boot 垫片（`STOCKBOOT` 标记）；+192/+208 MiB 是 `FBDUMP01`/`AUTORTN1` 诊断快照 | 塞不下 120 MiB 内核；要么整盘重做成 256 MiB FAT，要么用 `preload` |
| `preload` | LUN0 4K 块 `0x243E00`–`0x29B5FF`，**1400 MiB** | 原厂预装应用区（EROFS，实占 902.7 MiB，14 个预装 APK，2026-11-29 已审计），Arch 未使用 | **P2 定案落点：写 208 MiB payload**；代价是鸿蒙预装应用，可整盘恢复 |
| `reserved1` | LUN0，sector 10248，2040 sectors，**8 MiB** | 保留（FAT16 `MRR_CFG`，SimpleInit 配置盘） | 只够放配置，不能放根卷 |
| `userdata` | 512 B LBA **26062848**，**219,480,064 扇区 = 112,373,792,768 B** | **F2FS**；里面是 Arch 的 **16 GiB ext4 根镜像**（loop 挂载） | 若要 iPadOS 根/Data，必须从这里尾部切 |
| `super` | 4K 块 `0x55600`–`0x21FDFF`，约 **7.2 GiB** | 魔改 Android 逻辑分区容器 | 可考虑复用，但会破坏 Android/HarmonyOS，且容量偏小 |
| `cache` | 104 MiB | Android 启动时会被 BLKDISCARD | **不能放持久数据** |
| `misc` | 2 MiB | BCB | 只能清 command，不能整块擦 |

### 1.1 `patch` 内部结构（2026-11-28 从 `patch.img.gz` 离线解析，未碰设备）

`patch.img.gz`（60,520,988 B）解开是完整的 268,435,456 B 分区镜像。解析结果：

| 区域 | 内容 |
| --- | --- |
| 0 – 64 MiB | FAT32，卷标 `MRR_ESP`，512 B/簇、2 FAT、32 保留扇区、131,072 扇区 |
| +64 MiB | 原厂 boot 垫片：开头 8 字节 `STOCKBOOT` + `ANDROID!` 头 |
| +192 MiB | `FBDUMP01` 诊断快照 |
| +208 MiB | `AUTORTN1` 诊断快照 |

ESP 实况（FSInfo 计数，非文件估算）：

| 项 | 值 |
| --- | --- |
| 总容量 | 64 MiB（67,108,864 B） |
| 已用 | **29.8 MiB** |
| 空闲 | **33.2 MiB**（67,898 个空闲簇） |

ESP 里现有文件：

| 路径 | 大小 | 说明 |
| --- | ---: | --- |
| `/LINUX/IMAGE` | 16,119,693 B | Linux 内核（SimpleInit 的启动目标） |
| `/LINUX/INITRD.IMG` | 14,752,362 B | initramfs |
| `/LINUX/MRR-W29.DTB` | 134,951 B | 板级 DTB |
| `/SIMPLE~1.CON` | 1,290 B | SimpleInit 配置（内容见下） |
| `/LINUX-*.TXT` ×2 | 139,014 / 135,942 B | 启动日志 |

`/SIMPLE~1.CON` 关键内容（原文）：

```text
locates.esp.by_gpt_name = "patch"
locates.esp.by_disk_label = "gpt"
boot.configs.mrr-w29.mode = "linux"
boot.configs.mrr-w29.extra.kernel = "@esp:/linux/Image"
boot.configs.mrr-w29.extra.use_uefi = true
boot.configs.mrr-w29.extra.initrd = "@esp:/linux/initrd.img"
boot.configs.mrr-w29.extra.dtb = "@esp:/linux/mrr-w29.dtb"
```

含义：**`esp` 这个 locate tag 已经存在**（按 GPT 分区名 `patch` 定位），所以 `uefi.drivers = "@esp:/EFI/UniXNU/DarwinBoot.efi"` 不需要再造 tag；但 ESP 只剩 33.2 MiB，**只够放两个 EFI（148 KiB）和配置，放不下内核**。

UFS 型号：**Samsung KLUDG4UHDB-B2D1**（本地 storage 文档记录）；容量以本机为准。

## 2. UniXNU 对存储的要求

- payload（内核 + kext + 固件 + TrustCache）约 **208 MB**（dby 实测），需要 FAT 卷；
- iPadOS **System 卷（只读）** 与 **Data 卷（可写）** 需要块设备；
- `ShengUfs` 负责 UFS 控制器；SM8250 stream 已在 dby/gts 验证；
- 分区号/GPT 必须与 UniXNU 的 `board.toml` 对齐；
- Data 卷首次需要 macOS 生成种子（owner data），不能在 iPad 上“格式化”。

## 3. 可行方案（2026-11-28 按实测容量重排）

### 方案 A：现有 `patch` ESP 只放 EFI + 配置（本阶段唯一能马上做）

- 放 `\EFI\UniXNU\`：`UniXNU.efi`、`DarwinBoot.efi`（合计 148 KiB）+ `unixnu.toml`；
- 33.2 MiB 空闲足够，不动分区、不动现有 `LINUX/` 启动项；
- 只能验证到“菜单 / DarwinBoot 交接”，**放不下内核**（dby 实测 119.85 MiB）。

**这是第一阶段必须走的路。**

### 方案 B：把 `patch` 整盘重做成 256 MiB FAT32

- 能放 dby 级 208 MiB payload（95% 口径 243 MiB）；
- 代价：+64 MiB 处的 `STOCKBOOT` 垫片、+192/+208 MiB 的两处诊断快照会被清掉；
- 回滚：`out\backup-20261126\partitions\patch.img.gz`（60,520,988 B）原样 `fastboot flash patch` 即可；
- 不改 GPT，只重做分区里的文件系统；仍属刷写动作，阶段 2 得到同意后才做。

### 方案 C：用 `preload` 1400 MiB（2026-11-29 审计后定为 P2 落点）

- 4K 块 `0x243E00`–`0x29B5FF`，1,468,006,400 B；dby 的做法就是把 208 MiB payload 放这里；
- **内容已审计，不是空预留区**：EROFS、4096 B/块、231,087 块（实占 902.7 MiB），174 文件 / 40 目录，`/app` 下 14 个预装 APK（合计 923,067,766 B，Nebo 156 MB、百度搜索 100 MB、快手 87 MB、抖音 70 MB…），`/MRR-W29` 下 4 套桌面布局 xml 与预装权限白名单。详见 [`preload-audit-20261129.md`](preload-audit-20261129.md)、[`preload-tree.txt`](preload-tree.txt)；
- 镜像自带 AVB：尾部 `AVBf`、vbmeta 在偏移 1,467,658,240（348 KB，avbtool 1.2.0，含名为 `preload` 的 hash 描述符）；但本机回读的 `vbmeta` flags = 2（校验已关），覆盖它不会 brick；
- 9008 救砖包里有同尺寸 `preload.img`，可整盘恢复（恢复的是 Android 12 3.0.0.300 C00E200 的预装集合，未必等于现装鸿蒙 4 的集合）；
- 代价：鸿蒙侧 14 个预装应用与桌面布局消失，`/preload` 不可用；
- 好处：**不动 `patch` 里正在工作的 64 MiB ESP**（Arch 的 Image/initrd/dtb/simpleinit.conf 全在里面），剩余约 1.2 GiB 也够后面放 Data seed。

### 方案 D：从 `userdata` 尾部切 32 GB 给 iPadOS（最终方案）

UniXNU 的 `dual-system-partition.md` 思路：

```text
F2FS userdata（4 KiB block）
  ├─ 原 Arch 根镜像（16 GiB 文件）保留
  └─ 从尾部切出 32 GB → unixnu 分区（iPadOS System/Data）
```

但 MRR 与文档的差异：

- 文档默认“Android + TWRP + ADB”；MRR 是 Arch + U-Boot recovery；
- MRR 的 userdata 是 F2FS，**理论上支持 `F2FS_IOC_RESIZE_FS` 在线/离线缩容**；
- 必须在 **userdata 未挂载** 的环境下做（U-Boot/initramfs），不能一边跑 Arch 一边缩；
- 缩之前必须把 16 GiB Arch 根镜像和 userdata 元数据完整备份（`C:\mrr-backup\` 已有 7.7 GB 分段，但需重新校验）；
- 缩容失败可能导致 userdata 全丢，**这是全项目最高风险操作**。

### 方案 E：复用 `super` 7.2 GiB（不推荐）

- 优点：不动 userdata；
- 缺点：7.2 GiB 对 iPadOS System+Data 偏小，且会破坏 Android/HarmonyOS 逻辑分区；
- 结论：**不作为首选**，除非只做“最小系统 + 极小 Data”的实验。

### 方案 F：文件后端块设备（不现实）

- 在 userdata 里放一个 32 GB 文件，XNU 通过自定义 block driver 暴露为块设备；
- UniXNU 没有这种驱动；自己写等于新增一个存储栈，风险高于方案 D；
- 结论：**不推荐**。

## 4. 推荐决策（2026-11-28 修订）

| 阶段 | 存储动作 | 风险 |
| --- | --- | --- |
| P1（研究/启动） | 方案 A：只在现有 ESP 放两个 EFI + 配置 | 低 |
| P2（XNU 启动） | 方案 C：payload 写 `preload` 前 208 MiB（保留 `patch` 现状）；备选方案 B | 中 |
| P3（用户空间） | 备份后，从 userdata 尾部切 32 GB；离线 F2FS 缩容 | **高** |
| P4（日常） | iPadOS 根/Data 在 `unixnu` 分区；Arch 根镜像保留在原 userdata | 中 |

**红线：P3 之前，不做任何 `fastboot flash` 到 `userdata`/`super`/`vbmeta`；不运行 UniXNU 的 `dual_sys` 脚本原版（它假设 TWRP/ADB）。**

## 5. XNU 侧存储工作

1. `ShengUfs` 用 SM8250 stream（dby 钉 `NativeUfs-alioth@ab54059`）；
2. ADT 里描述 UFS 控制器、GPIO、时钟、电源；
3. 分区表：`unixnu` 分区的 LUN/扇区要写进 `board.toml`；
4. 根卷：System 只读 + Data 可写；Data 种子由 macOS 生成；
5. 文件系统：APFS 由 iPadOS 用户空间/内核组件处理，不是 Linux ext4/F2FS。

## 6. 结论

**存储是比驱动更早的“生死线”：** 现有 `patch` 里的 ESP 只有 64 MiB、空闲 33.2 MiB，**连 120 MiB 量级的内核都放不进**。所以“零破坏跑到 panic 日志”也需要先把 payload 放到别处。

2026-11-29 审计后定案：**P2 走 `preload`**（1400 MiB，写 208 MiB payload 到前段，余 1.2 GiB），代价只是鸿蒙侧 14 个预装应用，恢复材料是 9008 包里的同尺寸 `preload.img`；方案 B（`patch` 重做 256 MiB）降为备选，因为那会把当前 Arch 正在用的 64 MiB ESP 推倒重打包，剩下的 35 MiB 余量也顶不住 Data seed。真正进入用户空间还要切 `userdata`——完整备份、离线 F2FS 缩容、可回滚流程，一个都不能少。

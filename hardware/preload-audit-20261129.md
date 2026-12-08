# preload 分区内容审计

日期：2026-11-29
范围：只读取证（离线备份 + 9008 救砖包），未接触设备，未写入任何分区。

## 结论

`preload` 不是空预留区，是华为的**预装应用区**：

- 分区 1,468,006,400 B（1400 MiB，4K 块 0x243E00–0x29B5FF）；
- 文件系统 EROFS，4096 B/块，231,087 块 = 946,532,352 B（902.7 MiB），实占约 902.7 MiB；
- 内容 174 个文件 / 40 个目录：14 个预装 APK（合计 923,067,766 B，约 880 MiB 逻辑）+ 机型桌面布局/权限配置；
- 镜像自带 AVB（`AVBf` 尾标，vbmeta 348,096 B，avbtool 1.2.0，含名为 `preload` 的 hash 描述符）。

设备当前 `vbmeta` 的 flags = 2（签名校验已关闭，取自 2026-11-26 回读的 `vbmeta.img.gz`），所以覆盖 preload **不会让启动链拒绝启动**；代价只是鸿蒙侧丢预装应用。9008 救砖包里有一份尺寸完全一致的 `preload.img`，可整盘恢复。

## 取证路径

1. `out\backup-20261126\partitions\` 只有 22 个小分区（boot/recovery/patch/各种 vbmeta 等），**没有** preload、userdata、super——上次备份没覆盖它，这也是"内容未审计"的来源。
2. 找到 9008 包 `H:\matepad-linux\MatePadPro_MRR-W29_9008线刷救砖包_3.0.0.300_C00E200_安卓12_by酷安@某贼_2025.7.14-1.7z`（5.14 GB），用 bsdtar 列表确认 `images/preload.img` 为 1,468,006,400 B，与 GPT 里 preload 分区等长。
3. bsdtar 只抽该成员到 `E:\preload-audit\`（未解整包）。
4. 偏移 1024 的 magic 为 `E2 E1 F5 E0` → EROFS；`dump.erofs -s`：block 4096、blocks 231,087。
5. 用 `dump.erofs --ls --nid` 递归遍历，得到 213 行树（见 `preload-tree.txt`）。

## 内容清单

| 路径 | 内容 |
| --- | --- |
| `/MRR-W29/all/cn/xml/{5x5,5x6,6x4,7x5}/hw_launcher_cloud_workspace*.xml` | 四种桌面网格的云工作区布局 |
| `/MRR-W29/all/cn/permissions/privapp-permissions-preload.xml` | 预装应用特权权限白名单 |
| `/MRR-W29/all/cn/prop/local.prop`、`xml/DelAPKInstallListEMUI5Release.txt`、`xml/huawei_aweme_400_pre_install.config` | 机型配置与预装清单 |
| `/MRR-W29/all/cn/lib64/libBDoeminfo_baidusearch.so` | 百度搜索 OEM 信息库 |
| `/app/<name>/<name>.apk` + `/lib/arm{,64}/*.so` | 14 个预装应用及其原生库 |
| `/etc/meta.prop` | `ro.hw.hota.is_hwinit_preload_exists=false` |
| `/etc/component_version.txt`、`/etc/publicity_all.xml` | 组件版本、宣传图清单 |

预装 APK（字节，同 EROFS 中的 `Size`）：

| APK | 字节 |
| --- | --- |
| Nebo_PAD.apk | 156,525,154 |
| DayDayToBusiness_Pad.apk | 111,694,976 |
| BaiduSearch_Pad.apk | 100,465,716 |
| KuaiShou_Pad.apk | 87,236,615 |
| Douyin_Pad.apk | 70,525,689 |
| XiaoBanLongdhw_Pad_3.apk | 66,752,161 |
| WPS.apk | 59,234,223 |
| CAD_Pad.apk | 51,102,318 |
| Canva_Pad.apk | 50,662,618 |
| Toutiao_Pad.apk | 47,930,959 |
| Xiaohongshu_Pad.apk | 44,142,092 |
| FlimoraGo_Pad.apk | 39,053,417 |
| BabyBus_HD.apk | 24,991,813 |
| Calculator_PAD.apk | 12,750,015 |
| **合计** | **923,067,766** |

## AVB 状态

- `preload.img` 尾部 64 B 为 `AVBf`，指向偏移 1,467,658,240 的 vbmeta（348,096 B，avbtool 1.2.0，algo=1、auth=320、aux=768、hash=32、sig=256、pk=520）。
- 该 vbmeta 内有一个名为 `preload` 的 hash 描述符——按设计，原厂启动链会在启动时校验整盘内容。
- 本机 `vbmeta` 回读 flags = 2（`VERIFICATION_DISABLED`），说明这条校验在设备上已经是关闭状态；`out\avb-disabled\` 里另有一套 flags = 3（再关 dm-verity）的预备件。
- 因此覆盖 preload 不会 brick；但要回到"原厂原样"，只能整盘写回 `preload.img`（块的 hash 与 vbmeta 描述符才会重新一致）。

## 与 256 MiB 单 FAT（重做 patch）对比

| 维度 | preload（1400 MiB） | patch 重做 256 MiB 单 FAT |
| --- | --- | --- |
| 容量余量 | 208 MiB payload 后剩约 1190 MiB | 剩约 35 MiB（243.2 MiB 口径） |
| 破坏的东西 | 14 个预装 APK + 桌面布局/权限配置（鸿蒙侧） | 现有 64 MiB ESP（`LINUX/IMAGE`、`INITRD.IMG`、`MRR-W29.DTB`、`simpleinit.conf`、启动日志）+ `STOCKBOOT` 垫片 + `FBDUMP01`/`AUTORTN1` 诊断快照 |
| 对当前 Arch 启动 | 不动，ESP 原样 | 推倒重来，引导件要重打包 |
| 恢复件 | 9008 包 `preload.img`（同尺寸），但那是 Android 12 3.0.0.300 C00E200 的预装集合，未必等于现在鸿蒙 4 的集合 | `patch.img.gz`（整盘 256 MiB）+ 9008 包 `boot.img` 等 |
| AVB 影响 | 已关校验，不影响启动 | 同上 |
| 写入量 | 208 MiB（只写前段即可，不必整盘擦） | 256 MiB 整盘 |

## 判断与建议

**建议走 preload。** 决定性的不是容量，而是"别动正在工作的引导卷"：patch 的 64 MiB ESP 里是当前 Arch/SimpleInit 的全部启动件，重做成 256 MiB 单 FAT 等于把这套配置推倒重写；preload 不在启动链上，写坏了最坏结果是鸿蒙少一堆预装应用，且不牵连 Arch。

代价与前提：

1. 鸿蒙侧 14 个预装应用和四套桌面布局会消失（不是变砖）。恢复要整盘写回 `preload.img`，恢复的是 Android 12 那一版预装集合。
2. MRR 上还没实测 `fastboot flash preload`；同 SoC 的 dby_w09 是用它刷 208 MiB payload 的（`porting.toml` 有记录），可行但需在设备上确认。
3. 只写 208 MiB payload 到分区开头即可，尾部 497 MiB 的零区+vbmeta 留着也不会被读到；但 EROFS 头被覆盖后 `/preload` 就不可用，等于"半废"。
4. 动手前先保留 `preload.img` 原件与 sha256，并确认 payload 卷按 208 MiB 构建、SimpleInit 侧**新增** `locates.uxnu.by_gpt_name = "preload"`（`esp` 仍指 `patch`，别改），细节见 [`../roadmap/phase_2_payload_preload.md`](../roadmap/phase_2_payload_preload.md)。

## 未验证

- `fastboot flash preload` 在 MRR 上的实际可用性（bootloader 分区白名单）。
- 鸿蒙 4 在 `/preload` 缺失时的启动行为（推测降级而非拒绝启动）。
- 9008 包预装集合与设备现装鸿蒙 4 的差异范围。

## 取证产物

- `E:\preload-audit\...\images\preload.img`（1,468,006,400 B，从 7z 单成员抽出，未改动）
- `E:\preload-audit\tree.txt`（完整目录树）
- `E:\preload-audit\preload_vbmeta.bin`（镜像内嵌 vbmeta）
- 本目录 `preload-tree.txt`（树清单副本）

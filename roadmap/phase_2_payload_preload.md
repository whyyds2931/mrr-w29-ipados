# 阶段 2：payload 落 `preload`（定稿）

- 日期：2026-11-29
- 状态：方案定稿，**未执行任何写操作**；MRR 设备当前不可达，阶段 1 红线仍然有效（不刷 `userdata`/`super`/`vbmeta`）。
- 取代：本文取代 [`../hardware/storage.md`](../hardware/storage.md) 里“方案 B/C 二选一待定”的表述；方案 B（`patch` 重做 256 MiB）降为备选。

## 1. 为什么是 `preload`

2026-11-29 离线审计（[`../hardware/preload-audit-20261129.md`](../hardware/preload-audit-20261129.md)）的结论：

| | `preload` | `patch` 重做 256 MiB |
| --- | --- | --- |
| 容量 | 1400 MiB，写 208 MiB 后余约 1.2 GiB | 256 MiB，余约 35 MiB |
| 破坏的东西 | 鸿蒙侧 14 个预装 APK + 4 套桌面布局（仅数据区） | 当前 Arch 正在用的 64 MiB ESP（`LINUX/IMAGE`、`INITRD.IMG`、DTB、`simpleinit.conf`、启动日志）+ `STOCKBOOT` 垫片 + 两处诊断快照 |
| 对当前 Arch 启动 | 不碰 | 全推倒重打包 |
| AVB | 镜像自带 `AVBf`/vbmeta，但本机 `vbmeta` flags = 2，校验已关 | 同上 |
| 恢复件 | 9008 包 `images/preload.img`（1,468,006,400 B，尺寸与分区一致） | `patch.img.gz`（整盘 256 MiB） |

决定性因素不是容量，而是“别动正在工作的引导卷”。`patch` 是 Arch 的唯一启动卷，`preload` 不在启动链上。

## 2. 目标布局

```text
preload（GPT 名 preload，4K 块 0x243E00–0x29B5FF，1400 MiB）
├── 0 MiB … 208 MiB    FAT32 卷，卷标 MRR_UESP（簇 4 KiB）
│   └── EFI/UniXNU/
│       ├── DarwinBoot.efi      45,056 B（DXE，走 uefi.drivers）
│       ├── UniXNU.efi         106,496 B（应用，走 boot.configs.*.mode="efi"）
│       ├── unixnu.toml        与两个 EFI 同卷（UniXNU 只读自身卷）
│       └── Payloads/
│           ├── kernel.macho   约 120 MiB
│           └── kernel.macho.adt
└── 208 MiB … 1400 MiB  原 EROFS 残留（不可再挂载）
```

`patch` 保持原样：`simpleinit.conf`、`linux/Image`、`initrd.img`、`mrr-w29.dtb` 都不动。

## 3. SimpleInit 配置（追加到 `patch` 根目录 `simpleinit.conf`）

```text
locates.uxnu.by_gpt_name = "preload"
locates.uxnu.by_disk_label = "gpt"

uefi.drivers.darwinboot = "@uxnu:/EFI/UniXNU/DarwinBoot.efi"
boot.configs.ipados.mode = "efi"
boot.configs.ipados.desc = "iPadOS 17.7.11 (UniXNU)"
boot.configs.ipados.show = true
boot.configs.ipados.enabled = true
boot.configs.ipados.extra.efi_file = "@uxnu:/EFI/UniXNU/UniXNU.efi"
```

**不要改 `locates.esp.by_gpt_name`**：`esp` 仍被 `mrr-w29` 项引用。项名即 tag 的依据是 `docs/zh/config/locates.md` 与 `src/locate/locate.c:182`；已写进 [`../architecture/route_a_simpleinit_config.md`](../architecture/route_a_simpleinit_config.md) §2.1。

## 4. 构建 payload 卷（主机侧，不接触设备）

1. 生成 208 MiB FAT32 镜像，卷标 `MRR_UESP`，簇 4 KiB（512 B 簇在 208 MiB 上会产生 42 万簇，没必要）。
2. 按 §2 的目录树拷入两个 EFI、`unixnu.toml`、`Payloads/kernel.macho`、`kernel.macho.adt`。
3. 用 `tools/payload-size.py` 复核：逻辑大小 + FAT 占用 ≤ 208 MiB − 8 MiB 余量。
4. 记录镜像 sha256 与文件清单。

注意：这是 **FAT 卷镜像**，不是 UniXNU `payload.py` 产的 `payload.img`。路线 A 不经过 `payload.py` 的体积门（那是 dby 把 kernel 塞进 payload 卷的路径）。

## 5. 设备侧序列（阶段 2 得到同意后）

```text
fastboot flash preload mrr-uesp-208m.img
fastboot reboot recovery
```

红线：**刷完必须 `fastboot reboot recovery`，禁止 `fastboot reboot`**（会直接进鸿蒙）。

写之前：

- 保留 `preload.img` 原件与 sha256（来自 9008 包 `images/preload.img`，1,468,006,400 B）；
- 确认 `fastboot devices` 能列出设备、`fastboot getvar partition-size:preload` 返回 1,468,006,400；
- 记录当前 `vbmeta` flags（应为 2，校验已关）。

## 6. 回滚

```text
fastboot flash preload preload.img
fastboot reboot recovery
```

`preload.img` 是整盘 1400 MiB，写回即恢复 EROFS 与尾部 vbmeta，`/preload` 恢复可用。恢复的是 Android 12 3.0.0.300 C00E200 的预装集合。

## 7. 风险与未验证

| 项 | 状态 |
| --- | --- |
| `fastboot flash preload` 被 bootloader 放行 | **未实测**；同 SoC 的 dby_w09 用它刷过 208 MiB payload |
| 鸿蒙 4 在 `/preload` 缺失时的行为 | 未验证；推测降级（预装应用消失），不影响启动，因为不在启动链上 |
| 恢复集合与现装鸿蒙 4 的差异 | 未知；9008 包是 Android 12 版 |
| AVB 校验 | 已关（flags=2），写坏不会拒绝启动；但 preload 自身 hash 描述符意味着“整盘写回”才算原样 |
| `uefi.drivers.darwinboot` 加载失败时 SimpleInit 是否继续进菜单 | **未验证**（源码里 `boot_load_drivers()` 失败路径未实测）；最坏情况是 `@uxnu` 路径有问题导致启动停在驱动阶段 |
| 208 MiB FAT 在 1400 MiB 分区里 | 尾部残留不影响读取，SimpleInit 按分区起点找 FAT |

## 8. 验收标准（P2）

1. UEFI 起来后菜单出现 `iPadOS 17.7.11 (UniXNU)`，同时 `mrr-w29`（Arch）仍在且能启动；
2. 选 iPadOS 后串口出现 `loader v2 installed EL1`、`handing off 0 staged kext(s)`；
3. 缺 `kernel.macho` 时干净回菜单，不无限重试；
4. 全程 `patch` 内文件哈希不变（写前后各取一次 `LINUX/IMAGE` 的 sha256）。

## 9. 待办

- [ ] 主机侧生成 208 MiB FAT 镜像并复核容量
- [ ] 把 §3 配置片段追加进 `patch` 的 `simpleinit.conf`（写 ESP，非刷分区）
- [ ] 设备可达后实测 `fastboot flash preload`
- [ ] 写前后各记录 `patch` 与 `preload` 的 sha256

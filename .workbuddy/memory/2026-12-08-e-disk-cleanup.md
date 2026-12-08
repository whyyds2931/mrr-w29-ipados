# E:\mrr-w29-backup 删除清单

删除时间：2026-12-08 23:2x
操作：整个目录永久删除（不经回收站 —— E 盘当时仅 31 GB 空闲，装不下 222 GB 的回收站副本）
用户选择：在「按清单清 201 GB / 只删最大三项 163 GB / 整个目录全删 222 GB」中选择了第三项

## 删除前完整清单

| 子目录 | 大小 | 内容 |
|---|---|---|
| `wsl-recovery-r34` | 129.0 GB | `ext4-recovery.vhdx` 132,130 MB（WSL 构建环境恢复镜像） |
| `userdata-injected-20261205` | 18.4 GB | `arch-root.img` 16,384 MB + `.gz.part0/1` |
| `restore-latest-20261205` | 16.0 GB | `arch-root-restored.img` 16,384 MB |
| `upload` | 13.9 GB | `arch-root.img.zst` 7,131 MB + `part-03/04` |
| `recovery-baseline-20261126` | 13.7 GB | `seg01..segNN.gz` 分片基线 |
| `harmony-stock-3.0.0.300` | 10.1 GB | `super.img` 7,336 MB、`preload.img` 1,400 MB、`version.img` 576 MB（原厂鸿蒙固件） |
| `ipados` | 8.7 GB | `userdata-root.img` 8,948 MB + `userdata-root.json` |
| `tools` | 6.7 GB | `userdata-0x.simg` 分片 |
| `userdata-restore` | 2.0 GB | `userdata-head.img`、`userdata-1g.img`、`SHA256SUMS.txt` |
| `sparse` | 1.3 GB | `chunk_00.simg`、`pfull16.simg`、`pfull.simg` |
| `share` | 1.0 GB | `userdata-1g.img`、`backup-linux-on-device.sh`、`backup-run.sh` |
| `chunks` | 0.5 GB | `chunk_000.simg` |
| `c-cleanup-20261204` | 0.3 GB | `patch.img` 256 MB + 临时 `.tmp` |
| `xnu-cache-r30` | 0.3 GB | `payload.img` 208 MB、`kernel.macho` 119 MB |
| `scripts` | ~0 GB | 48 个备份/恢复脚本 |
| `userdata-build-test` | ~0 GB | `arch-boot.cfg`、`test.simg` |

合计约 **222 GB**。

## 已确认丢失的能力

- 本地刷回**官方鸿蒙 3.0.0.300** 的镜像（`super.img` / `preload.img` / `version.img`）
- iPadOS 的 `userdata-root.img` 原始备份
- WSL 构建环境（`ext4-recovery.vhdx`）—— 该环境本身早已删除，此镜像已无还原价值
- 设备 userdata 的 SHA256 校验基准

## 未受影响

- 项目成果：`H:\matepad-linux\port\MRR-W29-iPadOS\release\`（215 MB，含 r44 镜像）
- GitHub：https://github.com/whyyds2931/mrr-w29-ipados + Release `r44` 附件
- 机械盘其他目录：`BaiduNetdiskDownload`、`matepad`、`ProgramData`、`Premiere Pro 2023` 等均未动

## 执行结果

- `Remove-Item -Recurse -Force` 耗时 1.1 s（HDD 只删元数据），`E:\mrr-w29-backup` 已不存在。
- `Clear-RecycleBin -DriveLetter E` 报 `FailedToClearRecycleBin` Win32Exception，但实际已清空（残留 0 GB、空间已释放），属误报。

| 时点 | E: 空闲 | E: 已用 |
|---|---|---|
| 清理前 | 31.02 GB | 434.73 GB |
| 删 mrr-w29-backup | 253.05 GB | 212.71 GB |
| 清回收站 | **261.39 GB** | **204.37 GB** |

**合计释放 230.37 GB。** E 盘空闲率 6.7% → 56.1%。

清理后 E 盘剩余占用：`BaiduNetdiskDownload` 39.3 / `matepad` 13.3 / `ProgramData` 12.1 / `Premiere Pro 2023` 8.3 / `镜像` 7.7 / `360Downloads` 3.5 / `MyDrivers` 2.4 / `preload-audit` 1.4 GB。

## 未处理（待定）

- **C 盘仍只剩 11.6 GB（4.9%）** —— `ext4.vhdx` 118.76 GB，WSL 内部 103 GB 实占（`mrr-arch-build` 35 GB、`swapfile` 17 GB、其余旧 build 目录约 45 GB）。需要先清内部再 compact。
- `Disk 0`（Starsway 111.79 GB SSD，110.79 GB Linux root 分区）用户明确要求**不要动**。


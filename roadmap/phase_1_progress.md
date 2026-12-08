# 阶段 1 进度与判据（滚动记录）

- 最新进度（2026-12-05）：见 [r40 全局地址访问候选](r40_metal_global32.md)。r39实机GPU sub6/6退休，但BYTE8首轮仅8535/10240正确，长度回传异常，Metal handoff0。r40采用Mesa已有SSBO-to-global通路和精确软件范围；15项NIR回归、官方构建和最终镜像校验通过，已刷preload：首轮8422/10240，facts保持a5，GPU6/6但handoff0。转向完整A650参考栈差异核对。触摸/按键/背光内核保持r36版本；Metal系统合成尚未通过。
- 用途：一页回答“现在做到哪、哪些原结论被改、下一步做什么”。详细论证在对应专题文档里，这里只留结论和证据指针。

## 1. Go/No-Go 五项现状

| # | 判据 | 现状 | 证据 |
| --- | --- | --- | --- |
| 1 | UEFI 能加载 `UniXNU.efi` | **QEMU 通过，真机未做**。加载顺序 + DarwinBoot 协议 + `type="xnu"` 交接均已在 QEMU 用真实配置验证；SimpleInit 本体未跑。设备当前启动链是 `recovery` 的 U-Boot+FIT，不是 UEFI | [`../architecture/route_a_simpleinit_config.md`](../architecture/route_a_simpleinit_config.md)、[`../architecture/evidence/serial-xnu-entry.log`](../architecture/evidence/serial-xnu-entry.log) |
| 2 | FD 体积有可行方案 | **已绕开**：不改 7.34 MB FD，`DarwinBoot.efi` + `UniXNU.efi`（148 KiB）放 ESP，SimpleInit `uefi.drivers` 加载 | [`../architecture/boot_chain.md`](../architecture/boot_chain.md) |
| 3 | 最小 ADT 通过语法检查 | **通过**：`dtc` 编译 3,076 B DTB（仅 CPU/UFS） | VM `device/mrr-w29/dts/` |
| 4 | `patch` 能放 payload 且有回滚 | **方案有、容量被否**：ESP 只剩 **33.2 MiB**，放不下 120 MiB 内核；回滚件 `patch.img.gz` 存在 | [`../hardware/storage.md`](../hardware/storage.md) §1.1/§3 |
| 5 | IPSW 合法来源 + macOS Data 种子环境 | **未开始** | — |

结论：**阶段 1 还不能退出**。第 4 项从“可行”变成“必须先动分区或 preload”，第 5 项完全空白。

## 2. 2026-11-28 本轮记录

### 2.1 QEMU 1600×2560 竖屏实验（未达成）

- 目标：把 QEMU 的 GOP 换成 MRR 真实的 1600×2560，验竖屏菜单布局。
- 实测：AAVMF 始终输出 **1280×800**。试过 `virtio-gpu-pci,xres/yres`（`edid` 开/关）、VNC 后端、`virtio-vga`、`bochs-display`（缺 `vgabios-bochs-display.bin`），串口日志全部仍是 `ui: graphics 1280x800, scale 1, landscape layout`。
- 结论：**QEMU/AAVMF 这条线无法复现 MRR 的竖屏分辨率**，1600×2560 只能在真机上验；QEMU 证据停留在 1280×800。
- 源码旁证：UniXNU `package/UniXNUPkg/Library/UniXNULib/Ui.c` 有 portrait 分支——满足 `Width*1000 < PortraitBelow*Height` 时走竖屏，`Margin = Width/12`、`Scale = max(1, Width/270)`（1600 宽时 = 5）。也就是说代码支持竖屏，缺的是能出 1600×2560 GOP 的环境。

### 2.2 设备侧取证（未完成）

- LAN `192.168.1.123` 不通（ping、22 端口都失败）。
- USB 侧存在 Linux gadget 串口 `0525:A4A7`（COM27），但打开后写入超时——设备没在运行。
- 结论：本轮**没有从设备取到任何数据**；板级事实改用本地备份离线解析。

### 2.3 离线取证（完成，未碰设备）

- GPT：`H:\matepad-linux\out\gpt4.txt` 是 **4K 扇区** 的正确解析；`out/gpt.txt` 是按 512 B 解析同一张表，尺寸全错，**废弃**。
- `patch`：前 **64 MiB** 是 FAT32 `MRR_ESP`（实占 29.8 MiB、空闲 **33.2 MiB**）；+64 MiB 是原厂 `STOCKBOOT` 垫片；+192/+208 MiB 是 `FBDUMP01`/`AUTORTN1` 诊断快照。
- ESP 内容：`LINUX/IMAGE` 16,119,693 B、`LINUX/INITRD.IMG` 14,752,362 B、`LINUX/MRR-W29.DTB` 134,951 B、`SIMPLE~1.CON` 1,290 B、两份启动日志。
- SimpleInit 配置：已有 `locates.esp.by_gpt_name = "patch"`（tag `esp` 可直接用），`boot.configs.mrr-w29.mode = "linux"`、`extra.kernel = "@esp:/linux/Image"`、`extra.use_uefi = true`。
- `preload`：**存在**，4K 块 `0x243E00`–`0x29B5FF` = **1400 MiB**。
- `userdata`：512 B LBA **26062848**，**219,480,064 扇区 = 112,373,792,768 B**，与恢复契约一致。
- 板级号：`board-id=0x2070`、SoC id `356`（来自 `docs/dualboot-mrr-w29.md`、`docs/gravity-sensor-v3.md`，本轮只是汇总，不是新测）。

### 2.4 被改掉的结论

| 原结论 | 现在成立的说法 |
| --- | --- |
| `patch` 256 MiB 足够放 payload | `patch` 里只有 64 MiB FAT、空闲 33.2 MiB，**内核放不下**；要么重做成 256 MiB 单 FAT，要么用 `preload` |
| ESP 理论剩余约 150 MiB | 实测空闲 **33.2 MiB** |
| `preload` 是否存在未知 | **存在，1400 MiB** |
| 1600×2560 可用 QEMU 验 | AAVMF 固定 1280×800，只能真机验 |

### 2.5 真实配置下的 xnu entry 交接（完成）

用 `LoaderTest.efi`（复刻 SimpleInit 的 `LoadImage`/`StartImage`）加载真实 `unixnu.toml`：`default = "ipados"`、`type = "xnu"`、`path = "Payloads/kernel.macho"`、不写 `dtb`。串口输出：

```text
DARWINBOOT: loader v2 installed EL1
LOADER: ImageCodeType 0x1
UNIXNU: menu: shown 2 entries, default 0 'ipados', timeout 10000 ms
UNIXNU: boot: entry 'ipados' (iPadOS 17.7.11)
UNIXNU: xnu: handing off 0 staged kext(s) to loader
DARWINBOOT: boot refused: Not Found; firmware retained
UNIXNU: menu: entry 0 returned Not Found
UNIXNU: menu: shown 2 entries, default 0 'ipados', timeout -1 ms
```

说明：配置解析、xnu 交接、缺 payload 的拒绝路径、失败后回菜单全部成立，且不会无限重试。证据 [`../architecture/evidence/serial-xnu-entry.log`](../architecture/evidence/serial-xnu-entry.log)、[`../architecture/evidence/menu-xnu-entry-1280x800.png`](../architecture/evidence/menu-xnu-entry-1280x800.png)。

同一轮把 SimpleInit 侧的配置也从源码核准并写成可粘贴版本：`uefi.drivers.darwinboot` + `boot.configs.ipados.mode = "efi"` + `extra.efi_file`，见 [`../architecture/route_a_simpleinit_config.md`](../architecture/route_a_simpleinit_config.md)。

## 3. 下一步（按风险从低到高）

1. ~~**零风险**：把 `simpleinit.conf` 的 UEFI 入口方案写成可直接复制的配置片段，并在 QEMU 里用真实配置文件跑一遍解析~~ **已完成**（见 §2.5 与 [`../architecture/route_a_simpleinit_config.md`](../architecture/route_a_simpleinit_config.md)）。
2. **零风险**（下一项）：静态核对已确认 `BOOT_EFI` 的 `efi_file` 同样走 `fs_open` 的 locate 路径、缺文件会报 `open efi ... failed` 并回菜单；但要让 **SimpleInit 本体**在 QEMU 里跑，需要完整 EDK2 树 + AArch64 工具链（当前云主机没有，属于 30–60 分钟量级的重建），或者直接等真机验。
3. ~~**中风险**：真机确认 `preload` 里是什么（OTA 预装镜像还是可弃数据），再决定 B 还是 C~~ **已完成**（2026-11-29 离线审计：是预装应用区，含 14 个 APK；定案走 `preload`，见 [`../hardware/preload-audit-20261129.md`](../hardware/preload-audit-20261129.md)）。
4. **零风险**：P2 落点按 `preload` 定稿——配置改用 `uxnu` tag、payload 卷 208 MiB、上机序列与回滚，见 [`phase_2_payload_preload.md`](phase_2_payload_preload.md)。
5. **需备份**：上机前重新校验 `patch.img.gz`/`boot.img.gz`/`recovery.img.gz` 三件套的 sha256；`patch` 是全盘备份，可直接回滚。
6. **需实测**：`fastboot flash preload` 在 MRR 上是否被 bootloader 放行（同 SoC 的 dby 可用，MRR 未实测）。
7. **需用户决策**：刷 `boot` 换 UEFI（覆盖原厂鸿蒙启动，`recovery` 的 U-Boot 是唯一回退）。

## 4. 产物位置

- 本地文档：`H:\matepad-linux\port\MRR-W29-iPadOS\`（本页所在目录）
- 构建与 QEMU 证据：云主机 `/home/user/Doubao/chats/38455316915672066/MRR-W29-iPadOS/`
- 离线取证用到的备份：`H:\matepad-linux\out\backup-20261126\partitions\`（`gpt-sda-head.bin`、`patch.img.gz`）

# EDK II（UEFI 固件）研究报告

- 仓库：`https://github.com/tianocore/edk2`
- 分支 / commit：`master` / `aec2441aff9ab3f35ebe09d85847df46a523d21f`
- 提交日期：2026-11-27
- 研究日期：2026-11-28
- 已核验路径：`MdeModulePkg/Core/Dxe/DxeMain/DxeMain.inf`、`ArmPkg/Drivers/CpuDxe/CpuDxe.inf`、`MdeModulePkg/Universal/Disk/DiskIoDxe/DiskIoDxe.inf`、`FatPkg/EnhancedFatDxe/Fat.inf`、`MdePkg/Include/Uefi/UefiSpec.h`。
- 本地对应树：WSL `~/edk2-msm`（以三星 r8q 为底子），MRR 平台文件 `H:\matepad-linux\edk2-src\`。

## 1. UEFI 启动阶段

```text
SEC/PEI（或 PrePi） → DXE → BDS → OS Loader
```

- **SEC/PEI**：最早期的内存初始化、建立临时 RAM、把 DXE 核心搬到内存。ARM64 平台常用 **PrePi**（PEI 的简化版），因为很多 SoC 的 DRAM 已由更早的 bootloader 初始化。
- **DXE**：驱动执行环境，提供 `BootServices`/`RuntimeServices`/`Protocol`。UFS、FAT、GOP、HID、网络都在这一层。
- **BDS**：选择启动项，加载 EFI 应用/驱动，最后 `ExitBootServices` 交给 OS。
- **Runtime**：OS 运行期可调用的 `GetVariable`、`SetVariable`、`ResetSystem` 等。

## 2. 与 UniXNU 的关系

UniXNU 的 UEFI 固件是“Mu-Silicium 平台包 + UniXNU 自己的 DXE 驱动”：

- `UniXNUDxe`：注册启动项、加载 `UniXNU.efi`、传递 payload/ADT；
- `UniXNURamDiskDxe`：提供 RAM disk（当 payload 不走块设备时）；
- `DarwinBoot`：XNU 加载器（提供 `UniXNULoader` 协议）；
- `ArmDTPlatform`：生成/注入 Apple Device Tree；
- `GopFramebuffer`：把 UEFI GOP 帧缓冲交给 XNU 显示 kext；
- `ShengUfs`、`ShengHidInput`、`QcomGeniSpi`：块设备/输入/SPI 的 DXE 驱动。

这些驱动依赖标准 UEFI 服务：`SimpleFileSystem`、`BlockIo`、`GraphicsOutput`、`LoadedImage`、`EFI_DTB_TABLE`（自定义配置表）。**只要固件提供这些协议，UniXNU 的驱动就能加载。**

## 3. MRR-W29 已有的 EDK2 资产

这不是“从零做 UEFI”，MRR 已经有一整套可启动 Linux 的 EDK2：

| 文件 | 作用 |
| --- | --- |
| `H:\matepad-linux\edk2-src\mrr-w29.dsc` | 平台 DSC：组件、库、PCD |
| `H:\matepad-linux\edk2-src\mrr-w29.fdf.inc` | FV 布局、驱动包含 |
| `PlatformMemoryMapLib.c` | MRR 内存图（DRAM 保留区、帧缓冲、runtime 对齐） |
| `AutoReturnDxe.c` | 从 Linux 返回 UEFI 菜单；**不能留空壳**（会改内存布局导致 SimpleInit 崩） |
| `MrrButtonsDxe.c` | 音量/电源键 GPIO |
| `MrrHarmonyApp.c` | 从 ESP 写回 `boot` 分区启动鸿蒙 |
| `H:\matepad-linux\scripts\build_uefi.sh` | 构建脚本 |
| `H:\matepad-linux\scripts\pack_uefi.py` | 打包 Android boot（kernel ≤ 6,110,000 B） |

实测事实（`docs/uefi-line-standalone.md`）：

- FD 最近大小 **7,340,032 B**，加载基址 **0xCE000000**；
- 帧缓冲 **0x9C000000**，1600×2560，stride 6400；
- Android boot v2，kernel 槽是 gzip 后的 BootShim+FD，ramdisk 519,986 B；
- SimpleInit 菜单可从 ESP 读 `Image/initrd/dtb` 并 `StartImage`；
- `patch` 分区 256 MiB 里是 **64 MiB FAT32 ESP**（卷标 `MRR_ESP`，实占 29.8 MiB、空闲 33.2 MiB，2026-11-28 从 `patch.img.gz` 离线实测）；+64 MiB 起是原厂 `STOCKBOOT` 垫片与诊断快照，**不是 160 MiB ESP**。

## 4. 两条可选集成路线

### 路线 A：把 UniXNU 模块挂进现有 mrr-w29 固件（推荐先试）

- 在 `mrr-w29.dsc/fdf.inc` 里加入 `UniXNUPkg`、`DarwinBoot`、`ArmDTPlatform`、`GopFramebuffer`（或作为 ESP 里的 EFI 驱动加载）；
- 保留现有 UFS/面板/按键/内存图；
- 通过 SimpleInit 的 `uefi-bootmenu` 或新增菜单项启动 `UniXNU.efi`；
- 优点：复用已跑通的硬件初始化；缺点：FD 体积接近 boot 分区 6.11 MB 上限，需要裁剪/压缩，且 UniXNU 的启动项注册依赖 `UniXNUDxe`，要确认 SimpleInit 能否加载它。

### 路线 B：移植 Mu-Silicium 的 MRR 平台包

- 以 `uefi-dby_w09` / `uefi-gts7xlwifi` 为模板，新建 `mrr-w29Pkg`；
- 重做 UFS、面板、按键、PMIC、内存图；
- 优点：与 UniXNU 上游结构一致；缺点：工作量大，等于重做一遍已完成的 UEFI bring-up。

**结论：先走路线 A，把“UniXNU 能否在现有固件里跑起来”作为第一个实验；只有路线 A 失败，才考虑 B。**

## 5. MRR 需要补的 EDK2 工作

1. 确认 `SimpleInit` 能否 `LoadImage` 一个 ESP 里的 `UniXNU.efi`，以及能否加载 `DarwinBoot.efi` 作为 DXE 驱动；
2. 确认 `EFI_DTB_TABLE` 配置表在 MRR 固件里可安装/可读；
3. 确认 GOP 在 `ExitBootServices` 后仍可被 XNU 使用（帧缓冲不被回收）；
4. 确认 `patch` 分区作为 FAT ESP 时，payload 文件能被 UniXNU 读取；
5. 确认 FD 体积：加入 UniXNU 后 gzip 是否仍 ≤ 6,110,000 B；不够就裁 SimpleInit 主题/字体/无用驱动。

## 6. 结论

MRR 的 UEFI 不是瓶颈，反而是资产：**它已经能启动 Linux，说明 UFS、GOP、按键、内存图都通了。** 真正要验证的是“UniXNU 的 DXE 驱动/应用能否挂进这套固件”，而不是“有没有 UEFI”。

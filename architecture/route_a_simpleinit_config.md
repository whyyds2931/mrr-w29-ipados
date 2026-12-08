# 路线 A 的 SimpleInit 配置（可直接粘贴）

- 日期：2026-11-28
- 性质：不改 UEFI 固件（7.34 MB FD 不动），只在 ESP 上放两个 EFI + 追加几行 `simpleinit.conf`。
- 依据：`simple-init` 源码（`src/boot/drivers.c`、`src/boot/boot.c`、`src/boot/efi.c`）与 `docs/zh/config/*.md`；设备 `patch` 备份里现成的 `simpleinit.conf` 原文。

## 1. 设备上已经有的部分

`patch` 里前 64 MiB 的 FAT32（卷标 `MRR_ESP`）根目录有 `simpleinit.conf`（8.3 名 `SIMPLE~1.CON`），现有内容：

```text
locates.esp.by_gpt_name = "patch"
locates.esp.by_disk_label = "gpt"
boot.current = "mrr-w29"
boot.default = "mrr-w29"
boot.timeout = 0
boot.configs.mrr-w29.mode = "linux"
boot.configs.mrr-w29.extra.kernel = "@esp:/linux/Image"
boot.configs.mrr-w29.extra.use_uefi = true
boot.configs.mrr-w29.extra.initrd = "@esp:/linux/initrd.img"
boot.configs.mrr-w29.extra.dtb = "@esp:/linux/mrr-w29.dtb"
```

tag `esp` 已经定义好了，不需要再造。

## 2. 要追加的部分

```text
# 启动早期加载 DarwinBoot，注册 UniXNULoader 协议
uefi.drivers.darwinboot = "@esp:/EFI/UniXNU/DarwinBoot.efi"

# 菜单项：启动 UniXNU.efi
boot.configs.ipados.mode = "efi"
boot.configs.ipados.desc = "iPadOS 17.7.11 (UniXNU)"
boot.configs.ipados.show = true
boot.configs.ipados.enabled = true
boot.configs.ipados.extra.efi_file = "@esp:/EFI/UniXNU/UniXNU.efi"
```

键名/取值依据：

| 键 | 取值 | 依据 |
| --- | --- | --- |
| `uefi.drivers.<名>` | locate 路径 | `src/boot/drivers.c:61-70`：读键、`LoadImage`、只接受 `EfiBootServicesCode`/`EfiRuntimeServicesCode`、再 `StartImage` |
| `boot.configs.<id>.mode` | `"efi"`（`BOOT_EFI`=0x09） | `src/boot/boot.c:79` 的 `shortstring2bootmode()` |
| `boot.configs.<id>.extra.efi_file` | locate 路径 | `docs/zh/config/boot.configs.extra.efi.md`、`src/boot/efi.c` |

两个易错点：

- `DarwinBoot.efi` 是 **DXE 驱动**，只能走 `uefi.drivers`；`UniXNU.efi` 是 **EFI 应用**，只能走 `BOOT_EFI`。把应用塞进 `uefi.drivers` 会因类型不符被 unload。
- `unixnu.toml` 里 `type = "xnu"` 的 entry **不要写 `dtb`**；DarwinBoot 自己读 `kernel.macho.adt`，收到非空 DeviceTree 会直接拒绝。

## 2.1 部署到 `preload` 时的改法（2026-11-29 定案）

payload 落 `preload` 而不是 `patch` 时，**不要改 `locates.esp.by_gpt_name`**：tag `esp` 还被现有 `mrr-w29` 项的 `@esp:/linux/Image`、`initrd`、`dtb` 引用，改成 `preload` 会把这些一起指空。SimpleInit 的 `locates.<项名>` 项名就是 tag（`docs/zh/config/locates.md`、`src/locate/locate.c:182`），所以另开一个 tag：

```text
locates.uxnu.by_gpt_name = "preload"
locates.uxnu.by_disk_label = "gpt"

# 上面 §2 那 5 行改成走新 tag
uefi.drivers.darwinboot = "@uxnu:/EFI/UniXNU/DarwinBoot.efi"
boot.configs.ipados.mode = "efi"
boot.configs.ipados.desc = "iPadOS 17.7.11 (UniXNU)"
boot.configs.ipados.show = true
boot.configs.ipados.enabled = true
boot.configs.ipados.extra.efi_file = "@uxnu:/EFI/UniXNU/UniXNU.efi"
```

两条约束：

- UniXNU 读 `unixnu.toml` 用的是“它自己所在的卷”，所以 `UniXNU.efi`、`DarwinBoot.efi`、`unixnu.toml`、`Payloads/` 必须都在 `preload` 那个 FAT 卷里，不能一半在 `patch`。
- `patch` 上那份 `simpleinit.conf` 继续服务 Arch 的 `mrr-w29` 项，`boot.current`/`boot.default` 保持 `mrr-w29`；想让 iPadOS 当默认再改。

## 3. ESP 目标布局

```text
/
├── simpleinit.conf         现有，追加上面 5 行
├── linux/Image             现有 16.1 MB（别动）
├── linux/initrd.img        现有 14.75 MB
├── linux/mrr-w29.dtb       现有
└── EFI/UniXNU/
    ├── DarwinBoot.efi      45,056 B
    ├── UniXNU.efi          106,496 B
    ├── unixnu.toml
    └── Payloads/           kernel.macho + kernel.macho.adt（+可选 sidecar）
```

## 4. 容量：这一步能走，下一步不能

现有 ESP 空闲 **33.2 MiB**（见 [`../hardware/storage.md`](../hardware/storage.md) §1.1）。两个 EFI 合计 148 KiB，加配置只是百 KiB 级，**放得下**；但 `kernel.macho` 是 120 MiB 量级，**放不下**，必须等阶段 2 落到 `preload`（1400 MiB，已定案）或 `patch` 重做 256 MiB（备选）。

也就是说：这一步只能把系统推进到“菜单能选、DarwinBoot 能接、缺 payload 能干净退回”。

## 5. QEMU 已实测到哪一步

用 `LoaderTest.efi` 复刻 SimpleInit 的 `LoadImage/StartImage` 顺序，喂真实 `unixnu.toml`（`default = "ipados"`、`type = "xnu"`、无 `dtb`）：

```text
LOADER: LoadImage \EFI\UniXNU\DarwinBoot.efi: Success
LOADER: ImageCodeType 0x3
DARWINBOOT: loader v2 installed EL1
LOADER: StartImage \EFI\UniXNU\DarwinBoot.efi: Success
LOADER: LoadImage \EFI\UniXNU\UniXNU.efi: Success
LOADER: ImageCodeType 0x1
UNIXNU: menu: shown 2 entries, default 0 'ipados', timeout 10000 ms
UNIXNU: menu: timeout, booting default 0
UNIXNU: boot: entry 'ipados' (iPadOS 17.7.11)
UNIXNU: xnu: handing off 0 staged kext(s) to loader
DARWINBOOT: boot refused: Not Found; firmware retained
UNIXNU: menu: entry 0 returned Not Found
UNIXNU: menu: shown 2 entries, default 0 'ipados', timeout -1 ms
```

证实：xnu entry 解析正确、DarwinBoot 被调用、缺 payload 时干净拒绝、失败后自动回菜单且不再无限重试、两个 EFI 的类型（`0x3`/`0x1`）与加载方式匹配。

证据文件：[`evidence/serial-xnu-entry.log`](evidence/serial-xnu-entry.log)、[`evidence/menu-xnu-entry-1280x800.png`](evidence/menu-xnu-entry-1280x800.png)。

## 6. 仍未验证

- **SimpleInit 本体没跑**：QEMU 用的是测试夹具，不是 SimpleInit；`uefi.drivers` 的真实加载和图形菜单条目要真机确认。
- 1600×2560 竖屏布局未验（AAVMF 固定 1280×800，见 [`../roadmap/phase_1_progress.md`](../roadmap/phase_1_progress.md) §2.1）。
- `kernel.macho`/`.adt` 还不存在，现在只能到“拒绝并回菜单”。

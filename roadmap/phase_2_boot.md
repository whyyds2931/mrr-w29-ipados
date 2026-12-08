# 阶段 2：XNU 启动（最小闭环）

- 前置：阶段 1 Go/No-Go 全部通过。
- 目标：**现有 UEFI → UniXNU.efi → DarwinBoot → XNU 入口**，能看到 XNU 日志/panic；不要求根卷、不要求用户空间。
- 允许触碰：`boot`（UEFI 载荷）、`preload`（payload 卷）；**禁止** `recovery`/`userdata`/`super`/`vbmeta`/`metadata`/GPT；`patch` 作为 Arch 启动卷**保持不动**（只追加 `simpleinit.conf` 几行）。

## 1. 准备

1. 备份 `boot`、`patch` 的原始镜像与哈希；记录 GPT 分区表。
2. 准备回滚：保留当前可启动 Linux 的 `recovery`（U-Boot/FIT）不动；确保 `fastboot reboot recovery` 能回 Linux。
3. 构建最小 payload：
   - `kernel.macho`（预链接，iPadOS 17.7.11 profile）；
   - 最小 kext：`ArmDTPlatform`、`ShengUfs`（可选）、`GopFramebuffer`（可选）；
   - ADT（最小节点）；
   - `unixnu.toml`；
   - TrustCache（如需要）。
4. payload 放 `preload` 的 FAT 卷（208 MiB，卷标 `MRR_UESP`）；确认文件可读、大小 ≤ 208 MiB。详见 [`phase_2_payload_preload.md`](phase_2_payload_preload.md)。

## 2. UEFI 集成

- 优先方案 A'：SimpleInit 从 ESP `StartImage` `UniXNU.efi`；不增加 FD 体积。
- 若必须加 DXE 驱动：
  - 在 `mrr-w29.fdf.inc` 加 `UniXNUPkg`/`DarwinBoot`/`ArmDTPlatform`；
  - 体积预算 ≤ 6,110,000 B（gzip 后）；
  - 删旧 `.efi` 强制重建（`UEFI_CLEAN_BUILD=1`）。
- 保留 `AutoReturnDxe` 真实实现，**不能留空壳**。

## 3. 刷写与启动（仅 `boot`/`patch`）

```text
fastboot flash boot    <mrr-uefi-unixnu.img>
fastboot flash preload <mrr-uesp-208m.img>   # payload 卷
fastboot reboot recovery                     # 必须；禁止 fastboot reboot（会进鸿蒙）
```

> 刷完任何启动相关分区，**必须 `fastboot reboot recovery`**；不要用 `fastboot reboot`。这是本项目已踩过的坑，也是用户明确要求。

## 4. 观测

- UART/USB CDC 日志：`DarwinBoot` 打印 payload/ADT 地址、XNU 入口地址；
- XNU 第一条日志：`start.s`/`arm64_init`；
- 若 panic：记录 PC/LR、ESR、FAR、栈回溯；
- 若无输出：先查 UART 复用/波特率、GOP 是否被 `ExitBootServices` 回收、ADT 是否加载。

## 5. 验收标准

| 级别 | 判据 |
| --- | --- |
| B0 | UEFI 菜单能启动 `UniXNU.efi`，屏幕/串口有 UniXNU 日志 |
| B1 | `DarwinBoot` 校验 payload 成功，跳到 XNU 入口 |
| B2 | XNU `start.s` 第一条日志（UART/USB） |
| B3 | `PE_arm_init` 解析 ADT，打印 CPU/内存 |
| B4 | `bsd_init` 建立进程 0，不 panic（可以挂根卷失败） |

达到 B2 即“XNU 启动成立”；B3/B4 是下一层。

## 6. 失败分支

| 现象 | 首查 |
| --- | --- |
| UEFI 菜单没有 UniXNU 项 | FDF/DSC 是否包含；ESP 路径/文件名；`LoadImage` 返回码 |
| StartImage 返回错误 | PE/COFF 重定位（`.reloc` 为空会 `ImageBase+0` 崩）；删旧 `.efi` 重建 |
| DarwinBoot 校验失败 | payload 的 Mach-O 魔数/架构/签名；`kernel.macho` 是否预链接 |
| XNU 无日志 | UART 复用/波特率；`start.s` 是否跑；内存图/加载地址 |
| 早期 panic | ADT `reg`/`interrupts`；4K 页；DRAM carveout；GIC |
| 刷完进鸿蒙 | 用了 `fastboot reboot`；改回 `fastboot reboot recovery` |

## 7. 回滚

- `fastboot flash boot <原 boot 备份>`；
- `fastboot flash patch <原 patch 备份>`；
- `fastboot reboot recovery`；
- 若 fastboot 不可用：EDL/售后（尽量避免）。

## 8. 退出条件

- [ ] B2 稳定复现（连续 3 次能看到 XNU 日志）；
- [ ] 有可回滚的 `boot`/`patch` 备份；
- [ ] 知道下一个失败点（ADT/内存/存储/显示）。

只有 B2 稳定，才进入阶段 3（硬件）。

## 9. 结论

阶段 2 的目标不是“进系统”，而是“证明 XNU 能在 MRR 上跑起来”。**payload 放 `preload`、`patch`/`userdata` 不碰、随时能回 Linux**，是这一阶段的安全边界。

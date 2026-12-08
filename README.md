# MRR-W29 iPadOS 移植

在**华为 MatePad Pro 10.8（2021）**上运行真正的 iPadOS 17.7.11 用户空间 —— 不是模拟器，不是主题，是预链接的原生 4K XNU 内核 + iPadOS 的 System/Data 卷 + `launchd`。

当前状态：**有画面、可触摸**（r44）。交互卡顿未解决。

| | |
|---|---|
| 设备 | Huawei MatePad Pro 10.8 (2021)，MRR-W29 |
| SoC | Snapdragon 870 / SM8250-AC（kona），Adreno 650 |
| 内存 / 屏幕 | 8 GiB LPDDR5 / 1600×2560，stride 6400，32 bpp |
| 目标系统 | iPadOS 17.7.11（21H461），`xnu-10063.141.1` |
| 启动链 | UEFI → SimpleInit → `UNIXNU.EFI` → `DarwinBoot.efi` → `kernel.macho` → XNU |
| 最终镜像 | r44，208 MiB，刷入 `preload` 分区 |

---

## 现在能做什么

- ✅ **进到 iPadOS 用户空间**：`launchd` 启动，AMFI 标签校验通过
- ✅ **出画面**：Metal 前端 → metal2vulkan → Turnip，在 Adreno 650 上提交成功；presenter `verified=1`、`mismatch_rows=0`
- ✅ **可触摸**：Goodix GT7382 首读即识别，467 次 HID 上报，errors / timeouts / bad 全 0
- ✅ **背光**：双路 RT8555，亮度 455
- ❌ **交互卡顿**：r44 只是拷贝优化候选（`scanout_opaque4`，每线程 4 像素），`performance_improvement_verified=false`，**没有证明是根因修复**
- ❌ `EntryNotFound _asgDownV / _blendWithAlphaMaskB0`、严格 `BinaryArchiveMiss` 未解
- ❌ XNU 侧音频（AW88262）、无线（QCA6390）、电源（PM8150B）尚未移植（Linux 侧均已验证）
- ❌ 休眠唤醒、充电未验证

## 刷入

镜像不走 git（208 MiB 超 GitHub 单文件上限），在 **[Releases › r44](https://github.com/whyyds2931/mrr-w29-ipados/releases/tag/r44)** 里下载 `payload-mrr-w29-r44-final.img`。

```bash
fastboot -s <序列号> flash preload payload-mrr-w29-r44-final.img
fastboot -s <序列号> reboot
```

**只写 `preload`（1400 MiB，镜像 208 MiB）。** `boot` / `recovery` / `userdata` / `patch` / `super` / `vbmeta` 一律不动，保证 Linux 侧随时可回退。

SHA256：`87a062cdba9cca66cfe2ed19b28546aeda3003e54469d2dfc5e67763498a30bd`

## 仓库结构

```
release/
├── README.md            完整技术档案：镜像内容、启动参数、状态、重建步骤
├── image/               镜像校验/构建元数据 + Data seed（DBRDISK1，8 GiB 逻辑 / 1 MiB 实占）
├── device/              UniXNU-mrr_w29 设备层：board.toml、defconfig、scripts、kits、drivers、dts
├── core-patches/        主仓 UniXNU 的本地改动（490 行 patch + 未跟踪源码）
├── steps/               r42 图形栈前置、r44 全链路脚本、工具链 shims、r1–r43 历史脚本
└── docs/                r44 / r43 / r42 / r29 设计与验证记录

architecture/  feasibility/  hardware/  references/  roadmap/     前期调研与路线图
```

## 踩过的六个坑（都已闭环）

1. **`native-ufs-probe=10` 不是 root** —— 只做只读探针、不发布 IOMedia，必然 `ROOTDEVICETIMEOUT`。要 `native-ufs-root=1`。
2. **AMFI 拒 launchd**（`SIGKILL of launchd`，namespace 9 / code 8）—— 缺外部 TrustCache，补 `original-static-system.bundle` 后通过。
3. **`AMFI: No PMGR?`** —— 补 `sheng-platform-power` 的 `_sheng_pmgr_run` 调用点后通过。
4. **`tzinit - exited due to exit(30)`** —— `/private/var` 不可写。引入 Data seed + `XNU_OWNER_DATA_MOUNT` 后通过。
5. **Data seed 的「必须 macOS」死结** —— `make-data-seed.py` 依赖 `hdiutil`，但有公开仓把 macOS runner 生成的 seed 直接 commit 进仓库，拿来即用。压缩态 1 MiB 承载 8 GiB 逻辑，内核走 `NativeRamBlock` 的 big/sparse 路径。
6. **触摸不起** —— 3.008 V / 1.8 V 供电 + GPIO38 复位补齐后 SDA/SCL 才恢复高电平。

细节见 [`release/README.md`](release/README.md) §2。

## 安全红线

- 只刷 `preload`，不改 GPT，不动 `boot` / `recovery` / `userdata`
- 不把 elish / dby_w09 / gts7xlwifi 的镜像直接刷进 MRR
- 不分发任何未授权的 Apple 固件；`data-seed.dbr` 只是空种子（无用户数据）

## 参考项目

- [UniXNU](https://github.com/UniXNU/UniXNU) —— 让 XNU 在非 Apple ARM64 设备上启动的框架
- **dby_w09**（MatePad 11）—— 华为启动链 + 真 iPadOS 进锁屏的最近先例
- **gts7xlwifi**（Tab S7+）—— 同款 Adreno 650 的完整功能样板
- **elish**（小米平板 5 Pro）—— 同 SoC，常量可抄

## 文档

- [`release/README.md`](release/README.md) —— **从这里开始**：镜像内容、启动参数、重建步骤
- [`release/docs/r44_scanout_optimization.md`](release/docs/r44_scanout_optimization.md) —— r44 改动与验证口径
- [`release/docs/项目总览-2026-12-04.md`](release/docs/项目总览-2026-12-04.md) —— 2026-12-04 前的完整研究记录（分区审计、四个板级缺口、阶段路线）

## 声明

个人设备移植实验，与华为、Apple 无关。不含任何 Apple 固件、密钥或用户数据。

# 调研源清单（2026-11-28）

本文件记录本轮实际读取的仓库、分支、commit、获取方式与本地落点。所有分析文档引用时以这里的 commit 为准；仓库 HEAD 会变，commit 不会。

## 1. UniXNU 四个设备仓库

| 名称 | 用户给的原 URL | 实际仓库（文档/目录核实） | 分支 | Commit | 提交日期 | 本地落点 |
| --- | --- | --- | --- | --- | --- | --- |
| UniXNU 主项目 | `https://github.com/UniXNU/UniXNU` | 同左 | `main` | `fdf81eaa832ce5c850d3c53c698407aa722a4653` | 2026-11-28 | `~/ipados-research/repos/UniXNU` |
| elish | `https://github.com/UniXNU/UniXNU-elish` **404** | `https://github.com/hpadmx/UniXNU-elish`（`docs/devices/elish.md` 第 5 行） | `master` | `3481d725ffda7f147d1b4d3bb9dea5748f6126f8` | 2026-11-01 | `~/ipados-research/repos/UniXNU-elish` |
| dby_w09 | `https://github.com/UniXNU/UniXNU-dby_w09` **404** | `https://github.com/WQSQW/UniXNU-dby_w09`（`docs/devices/dby-w09.md` 第 3 行） | `main` | `715814d07840c817317892d5a585f4a3e769e343` | 2026-11-09 | `~/ipados-research/repos/UniXNU-dby_w09` |
| gts7xlwifi | `https://github.com/UniXNU/UniXNU-gts7xlwifi` **404** | `https://github.com/rui12366B/UniXNU-gts7xlwifi`（`docs/devices/gts7xlwifi.md` 第 3 行） | `main` | `88b34f97100a01aab4ea6b86dc9c748b2114c382` | 2026-11-11 | `~/ipados-research/repos/UniXNU-gts7xlwifi` |

> 重要事实：用户给出的三个设备仓库 URL 在 `UniXNU` 组织下均返回 404；UniXNU 官方设备页指向维护者个人 fork。后续所有引用以实际 fork 为准。
>
> 另一处不一致：UniXNU 设备目录把 elish 写作“Xiaomi Pad 5 Pro Wi-Fi”，elish 仓库 README 第 9 行写作“小米平板 5 Pro 5G（codename elish）”。本报告按“elish = 小米平板 5 Pro 系列、SM8250-AC”处理，具体蜂窝/Wi-Fi 版本标记为待确认。

## 2. 设备仓库内被引用的配套仓库

| 名称 | 仓库 | Commit | 用途 |
| --- | --- | --- | --- |
| uefi-dby_w09 | `https://github.com/WQSQW/uefi-dby_w09` | `423e222159dfa159d788769554007455d34e6193` | dby_w09 的 Mu-Silicium UEFI 平台，README“Firmware boot message”节引用 |
| SM8250 common（dby 钉） | `https://github.com/FFT-infra/UniXNU-sm8250-common` | `a6e7e36caab58f5b9a5625dbdb8da2bf290fa5cc` | dby `feeds.toml:15-19` |
| SM8250 common（gts 钉） | 同上 | `166235ec2480ff0992627b7aafa15c65ce6b4efa` | gts `feeds.toml:1-6` |
| NativeUfs-alioth（dby 钉） | `https://github.com/FFT-infra/NativeUfs-alioth` | `ab5405905a1892da03a9a53e0fa3dcd255d04055` | dby `feeds.toml:25-29`，SM8250 UFS stream |
| ArmCpu（dby 钉） | `https://github.com/xVanTuring/ArmCpu` | `a9c4585dbb1b75b8594dd0ae54962cc59969d98f` | dby `feeds.toml:42-46`，簇类型/多核 |
| DarwinBoot | `https://github.com/UniXNU/DarwinBoot` | `5243c68ec332a227fe3680cd5da6d5a0e127035c` | XNU 加载器；主仓 `drivers/DarwinBoot` 是子模块 |

## 3. 底层参考仓库

| 名称 | 仓库 | 分支/Commit | 提交日期 | 取用方式 | 本轮用途 |
| --- | --- | --- | --- | --- | --- |
| Apple XNU | `https://github.com/apple-oss-distributions/xnu` | `main` / `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea` | 2025-10-04 | GitHub API 读取目录与文件存在性 | ARM64 启动、Mach/BSD/IOKit 结构 |
| OpenCorePkg | `https://github.com/acidanthera/OpenCorePkg` | `master` / `ebea824880706ac9faa8ee45604245de62be658b` | 2026-11-02 | GitHub API 验证 `Docs/Configuration.tex`、`Platform/OpenCore/OpenCore.inf` | 对比“通用 UEFI 引导管理器”边界 |
| EDK II | `https://github.com/tianocore/edk2` | `master` / `aec2441aff9ab3f35ebe09d85847df46a523d21f` | 2026-11-27 | GitHub API 验证 `DxeMain.inf`、`CpuDxe.inf`、`DiskIoDxe.inf`、`Fat.inf`、`UefiSpec.h` | DXE/BDS/启动服务；对照本机 edk2-msm |
| AsahiLinux docs | `https://github.com/AsahiLinux/docs` | `main` / `91f1406b16b0cd0d2ff9c08d9f3cabc041b33e47` | 2026-11-19 | GitHub API 仓库元数据 | 逆向方法论、平台 bring-up 组织方式 |
| AsahiLinux linux | `https://github.com/AsahiLinux/linux` | `main`（未固定 commit，仅确认仓库存在） | — | GitHub API 仓库元数据 | Apple Silicon 下游内核参考，不作为代码来源 |
| AsahiLinux gpu | `https://github.com/AsahiLinux/gpu` | `main`（未固定 commit，仅确认仓库存在） | — | GitHub API 仓库元数据 | GPU 逆向文档参考 |
| Mesa | `https://gitlab.freedesktop.org/mesa/mesa` | `main` / `f71656c6cd9d1a4fbf7ac840418785245b490107` | 2026-11-28 | GitLab API 验证 `src/freedreno`、`src/freedreno/vulkan`、`src/gallium/drivers/freedreno`、`src/freedreno/drm` | Freedreno/Turnip 结构；gts 的 AdrenoMetal 后端 |

## 4. XNU 关键路径存在性核验

以下路径在 `apple-oss-distributions/xnu` `main` 上通过 GitHub Contents API 返回 HTTP 200（2026-11-28 核验）：

- `osfmk/arm64/start.s`
- `osfmk/arm64/arm64_init.c`
- `pexpert/pexpert/arm64/PE_arm_init.c`
- `bsd/init/main.c`
- `iokit/IOKit/IOKitLib.h`

## 5. 本地 MRR-W29 证据

| 主题 | 文件 |
| --- | --- |
| 当前状态总索引 | `H:\matepad-linux\docs\INDEX.md` |
| UEFI 线 | `H:\matepad-linux\docs\uefi-line-standalone.md` |
| 显示 | `H:\matepad-linux\docs\display-panel-otm1901a-verified.md` |
| 触摸 | `H:\matepad-linux\docs\mrr-config-snapshot-20261127.md`、`.scratch\touch-rate\driver\gt7382-frame.h` |
| 音频 | `H:\matepad-linux\docs\audio-v102-final-config.md`、`audio-dual-sync6-primary-result.md`、`audio-original-source-and-speaker-history.md` |
| 无线/蓝牙 | `H:\matepad-linux\docs\arch-real-device-verification.md` §15、`bluetooth-audio-20261125.md` |
| 存储/分区 | `H:\matepad-linux\docs\backup-before-super-flash-20261126.md`、`linux-storage-validation.md` |
| 电源/充电 | `H:\matepad-linux\docs\current-latest-otg10-20261125.md`、`power-suspend-serial-fix-20261126.md` |
| 设备树 | `~/matepad-linux-kernel/arch/arm64/boot/dts/qcom/sm8250-huawei-mrr-w29-common.dtsi` |

## 6. 取证限制

- 本轮不下载 iPadOS IPSW，不做任何刷写或分区修改。
- 仓库以 tarball 快照方式取得，不含 `.git`；commit 来自 GitHub API 的 `commits` 端点，日期来自同一响应。
- 未对每个仓库做全量编译；结论以 README、`board.toml`、`porting.toml`、`docs/` 与源码目录为准，未执行的部分在文档中标注“未确认”。

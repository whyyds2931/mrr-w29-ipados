# MRR-W29 iPadOS 移植 — 最终归档

> 设备：华为 MatePad Pro 10.8（2021）**MRR-W29**
> SoC：Snapdragon 870 / **SM8250-AC（kona）**，Adreno 650，8 GiB DRAM
> 面板：1600×2560，stride 6400，32 bpp
> 目标系统：**iPadOS 17.7.11（21H461）**，原生 4K XNU

本目录是项目收敛后的唯一交付物：**一个可刷镜像 + 设备层源码 + 构建脚本 + 关键文档**。
其余中间镜像、构建树、真机采集原始日志已清理，不再保留。

---

## 1. 最终版本

| 项 | 值 |
|---|---|
| 镜像 | `image/payload-mrr-w29-r44-final.img` |
| 大小 | 218,103,808 字节（208 MiB） |
| SHA256 | `87a062cdba9cca66cfe2ed19b28546aeda3003e54469d2dfc5e67763498a30bd` |
| 版本标签 | `sheng-build-tag=mrr-r44-scanout` |
| 校验报告 | `image/payload-mrr-w29-r44-final.img.verified.json` |
| 构建记录 | `image/payload-mrr-w29-r44-final.payload.json` |
| Data seed | `image/data-seed.dbr`，1,073,280 B，SHA256 `16975fb5fc39b2d99922d0a426ca219708c2b8c4a709f5bd26eac6e30a0bf946` |

**刷入（只写 preload，其他分区一律不碰）：**

```bash
fastboot -s UDT6R21714000933 flash preload image/payload-mrr-w29-r44-final.img
fastboot -s UDT6R21714000933 reboot
```

分区事实：`preload` 1400 MiB（`fastboot getvar partition-size:preload` → `0x57800000`），镜像 208 MiB，余量充足。
`boot` / `recovery` / `userdata` / `patch` / `super` / `vbmeta` / `metadata` 均不动，保持 Linux 侧可回退。

### 镜像内容

```
EFI/UniXNU/
├── UNIXNU.EFI              # UEFI 应用（SimpleInit 菜单 + payload 装载）
├── DarwinBoot.efi          # DXE driver，实现 UniXNULoader 协议
├── unixnu.toml             # 启动项、内核参数、timeout=3
└── Payloads/
    ├── kernel.macho        # 预链接内核（含 panic screen / 进度条补丁）
    ├── kernel.macho.adt    # 设备树（chosen/memory-map 含 PackedRAMDisk、TrustCache）
    ├── kernel.macho.trustcache
    ├── gpu-addon.*         # Adreno Metal → metal2vulkan → Turnip 图形栈
    └── scratch-data.img    # 压缩态 Data seed（DBRDISK1，逻辑 8 GiB，实占 1 MiB）
```

关键内核参数（完整列表见 `payload.json`）：

```
-v serial=3 debug=0x14e qcom-usb-debug=1
native-ufs-root=1 sheng-pmgr=2
offline-mobile-graphics-load=1 offline-mobile-graphics-client=1
mrr-bl=1 mrr-touch=1 gpu-addon=1 fb-gpu=1 fb-wc=1
apfs_shared_datavolume panic_on_crash_disabled=1 vsync=60
```

---

## 2. 当前状态（截至 2026-12-05 最后一次真机采集）

**r44 已刷入并跑通到「有画面 + 可触摸」：**

- 真机采集：`basic_gpu_pass=true`，presenter `verified=1`、`mismatch_rows=0`、`vector_check=1`、`vector_frames=1`
- 触摸：GT7382 首次读取即识别，467 次成功 HID 上报，errors / timeouts / bad 全 0（r29 起稳定）
- 背光：双路 RT8555，亮度 455
- 图形：Metal 前端 → metal2vulkan → Turnip 全链路在 A650 上提交成功

**明确未完成：**

| 项 | 状态 |
|---|---|
| 交互卡顿 | r44 只是拷贝优化**候选**，`performance_improvement_verified=false`，未证明是根因修复 |
| `EntryNotFound _asgDownV / _blendWithAlphaMaskB0` | 未解，未用「虚报函数存在」绕过 |
| 严格 `BinaryArchiveMiss` | 未解 |
| HID ABI | 计划在 r45 用 `steps/r45/inspect-r45-hid-abi.py` 核查（原脚本已归档在 `steps/`） |
| 音频 AW88262 / 无线 QCA6390 / 电源 PM8150B | Linux 侧已验证，**XNU 侧尚未移植** |
| 休眠唤醒 / 充电 | 未验证 |

### 已闭环的根因（历史，供复盘）

1. **probe-only → 真正的 root**：`native-ufs-probe=10` 只做只读探针，不发布 IOMedia，必然 `ROOTDEVICETIMEOUT`。
2. **AMFI SIGKILL launchd**：缺外部 TrustCache → 补 `original-static-system.bundle` 后闭环。
3. **`AMFI: No PMGR?`**：补 `sheng-platform-power` 调用点（`_sheng_pmgr_run`）后闭环。
4. **`tzinit - exited due to exit(30)`**：`/private/var` 不可写 → 引入 Data seed + `XNU_OWNER_DATA_MOUNT` 后闭环。
5. **Data seed 的「必须 macOS」死结**：改用公开仓已提交的 seed（`DBRDISK1` 压缩态，1 MiB 承载 8 GiB 逻辑），内核走 `NativeRamBlock` 的 big/sparse 路径。
6. **触摸不起**：3.008 V / 1.8 V 供电 + GPIO38 复位补齐，SDA/SCL 才恢复高电平。

---

## 3. 目录说明

```
release/
├── README.md                  ← 本文件（唯一入口）
├── image/
│   ├── payload-mrr-w29-r44-final.img          最终镜像
│   ├── payload-mrr-w29-r44-final.img.verified.json
│   ├── payload-mrr-w29-r44-final.payload.json 构建元数据（各组件的 sha256、参数）
│   ├── data-seed.dbr                          Data 卷种子（1 MiB 压缩态 / 8 GiB 逻辑）
│   └── owner-data-32m.dbr                     32 MiB 版 Data seed（小内存调试备选）
├── core-patches/              ← 主仓 UniXNU 的本地改动（WSL 环境已删，仅留这些）
│   ├── tracked-changes.patch       490 行：payload.py / build-xnu / prepare-xnu-source 等
│   ├── gop-framebuffer-changes.patch  NativeLegacyDisplay.cpp 的子模块改动
│   ├── series                      XNU 补丁序列
│   └── untracked/                  未纳入 git 的源码：drivers/DarwinBoot、
│                                   drivers/RamBlock、kits/VerifiedRoot、GopFramebuffer
├── device/                    ← UniXNU-mrr_w29 设备层源码（3.9 MB / 340 文件）
│   ├── board.toml             板级配置：内存窗口、启动参数、archives 构建步骤
│   ├── configs/mrr_w29_defconfig  内核配置（切 root 全套开关）
│   ├── porting.toml / dts/    移植描述与硬件设备树
│   ├── scripts/               设备层覆盖脚本（19 个，优先于 core 版本）
│   ├── kits/ drivers/ package/ 板级驱动与桩（PMGR、USB debug、显示探针等）
│   ├── patches/ docs/ tests/
│   └── （已排除 .cache 固件缓存与 refer 参考资料）
├── steps/                     ← 构建与验证脚本（按序号执行，路径需按 §4 调整）
│   ├── r42-prereq/            Metal / metal2vulkan / Turnip 栈构建（r44 的前置）
│   ├── r44/                   r44 本体：setup → prepare → build → translate → finalize → audit → flash
│   │   ├── r44-source-overlays/    r44 相对基线的**全部**源码改动（6 个文件）
│   │   ├── r44-source-hashes.json
│   │   └── *.json / *.log          构建与刷机记录
│   ├── shims/                 Linux 上跑 macOS 工具链的兼容层（原 ~/ipados-research/.shim）
│   │   ├── xcrun              把 -dynamiclib/-isysroot 映射到 Linux 等价物
│   │   ├── python3 -> 3.11    主仓需 tomllib
│   │   ├── llvm-objcopy       Mach-O 段/符号修补（Ubuntu llvm-objcopy 只支持 ELF）
│   │   └── payload/           内核构建阶段前置的真实 objcopy（-O binary 用）
│   └── archive/               187 个历史脚本（r1–r43）+ logs/ 34 份 r19–r29 构建日志
└── docs/                      ← 关键文档快照
    ├── 项目总览-2026-12-04.md
    ├── r44_scanout_optimization.md
    ├── r43_display_tick.md
    ├── r42_matched_a650_stack.md
    └── r29_touch_power.md
```

---

## 4. 重建说明

### 4.1 环境依赖（WSL Ubuntu 22.04）

> **2026-12-08 更新：整个 `~/ipados-research`（33 GB）已删除**，下表的「原位置」全部不复存在。
> 保留下来、可复现的只有本归档内 `device/`、`core-patches/`、`steps/`（含 `shims/`）。
> 重建需按下表重新准备环境。

| 组件 | 原位置（已删） | 重建方式 |
|---|---|---|
| 工具链 | `/opt/unixnu-linux/{CommandLineTools,XcodeDefault.xctoolchain}` | 仍在，未受影响 |
| 主机工具 | `llvm-21`、`ld64.lld`、glslang 16.7 | 已安装在系统，未受影响 |
| iOS SDK | `~/ipados-research/metal-r34/ios-sdks/iPhoneOS17.5.sdk` | **已删**，需重新获取 533 MB SDK |
| Python | `metal-r34/py311-bin/python3` | **已删**，改用系统 `python3.11` |
| 主仓 | `~/ipados-research/repos/UniXNU` | **已删**，重新 clone `https://github.com/UniXNU/UniXNU.git`，再打 `core-patches/tracked-changes.patch` |
| 参考仓 | `UniXNU-dby_w09` / `UniXNU-gts7xlwifi` | **已删**（原本也无 remote，属一次性参考） |
| 设备层 | `release/device/` | 本归档，完好 |
| 内核构建产物 | `out/mrr-w29/...` 17 GB、`out/ipsw` 8 GB | **已删**，需按 §4.3 重新编 |

### 4.2 重要：r44 的构建根已不存在

`steps/r44/*.py` 里写死的 `root = /home/whyyds/ipados-research/reference-r42/UniXNU` **已被删除**。重建时：

1. 把 `release/device/` 放回 `~/ipados-research/repos/UniXNU-mrr_w29/`（或任意路径），按 `board.toml` 的 archives 段重编内核、ADT、EFI。
2. 检出与 r42 同版本的 UniXNU 树，把 `steps/r44/r44-source-overlays/` 覆盖进去 —— **r44 相对基线的改动只有这 6 个文件**，sha 见 `r44-source-hashes.json`。
3. 把脚本里的 `root` / `task` 两个常量改成实际情况（原值为 `reference-r42/UniXNU` 与 `H:\...\.scratch`）。
4. 依次执行：

```bash
# r42 前置（图形栈）
python3 steps/r42-prereq/fetch-r42-reference.py
python3 steps/r42-prereq/prepare-r42-reference.py
python3 steps/r42-prereq/fix-r42-cross-tools.py
python3 steps/r42-prereq/build-r42-userspace.py bridge|turnip|frontend
python3 steps/r42-prereq/qualify-r42-reference.py
python3 steps/r42-prereq/check-r42-frontend.py

# r44 本体
python3 steps/r44/setup-r44-build.py          # 注入 vector path 判定 + 生成 r44 构建脚本
python3 steps/r44/prepare-r44-scanout.py      # 生成 scanout_opaque4.ll 等源码
python3 steps/r44/build-r44-userspace.py frontend
python3 steps/r44/translate-r44-scanout.py
python3 steps/r44/finalize-r44-scanout.py     # 只替换 addon + trust + 版本标签，内核/ADT/EFI 沿用 r43
python3 steps/r44/audit-r44-scanout.py        # FAT 回读、逐 4K 签名、参数上限 928<1000
python3 steps/r44/flash-r44-scanout.py        # 校验 sha 后只刷 preload
python3 steps/r44/record-r44-hardware.py
```

`finalize-r44-scanout.py` 会断言基线 r43 镜像的 sha（`b028c357…`）与目标镜像不存在，属于**防覆盖保护**，重建时按需调整。

### 4.3 内核与板级配置

- 内核开关全在 `device/configs/mrr_w29_defconfig`：`XNU_VERIFIED_ROOT_PROBE`、`XNU_NATIVE_UFS`、`XNU_OWNER_*`（cache/boot-manifest/union-systemos/data-mount）、`XNU_SHENG_PMGR`、`XNU_NATIVE_RAM_BLOCK`、`XNU_OWNER_DATA_VOLUME_UUID=04E7E14D-FAA4-4C36-95CA-75390B9BC0FE`。
- Data 卷 UUID 必须与 `image/data-seed.dbr` 内的卷 UUID 逐字符一致，否则挂载返回 ENOENT，内核在 `kern_exec.c:8190` panic `offline scratch Data mount failed: 2`。
- `board.toml` 里 `packed_data_ramdisk = true` 不可去掉；ADT 必须出现 `PackedRAMDisk` 节点，否则 DarwinBoot 会把 8 GiB 逻辑尺寸展开进 4 GiB 窗口。

---

## 5. 安全红线（继续有效）

- 只刷 `preload`。
- 不改 GPT、不改 `boot` / `recovery` / `userdata`。
- 不把 elish / dby_w09 / gts7xlwifi 的镜像直接刷进 MRR。
- 不下载、不分发未授权的 iPadOS 固件；`data-seed.dbr` 仅为本地调试用空种子。

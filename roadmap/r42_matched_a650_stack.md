# r42：完整配套 A650 图形用户态

日期：2026-12-05。目标是在 MRR-W29 / iPadOS 17.7.11 上验证配套旧栈，解决当前 Metal 被新运行库特性要求阻断的问题。参考资料包括 gts7xlwifi、pipa、umi、cas、sheng；实际用户态版本以 gts7xlwifi 已记录系统合成的版本为基线。参考机仍记录过卡顿、GPU fault 和旋转问题，不能视为本机成功保证。

## 版本与边界

| 层 | 精确输入 |
| --- | --- |
| 核心构建配方 | `62be7bc54266f0a731796ee71395963abccc0687` |
| AdrenoMetal | `83b667824cb88c89473480cdf0c2c7276cd3ffc8` + T970 两个用户态补丁 |
| metal2vulkan | `555b13d57e09bff70996a88cff64f1275256d5cf` + 对应桥接脚本的 11 个补丁 |
| Mesa | `85fda3b36405bcaea8bffc64aa4f2651dc90770d` + 旧版配方及修正后的 BO retirement 补丁 |
| 本机内核 | 复用 r41，最终载荷 SHA256 `dc0ec800bec97a4c6e801ceadb19825e30998c44862d8261ca98894d816cb2de` |

构建目录：WSL `MRR-W29-Recovery-R34` 的 `/home/whyyds/ipados-research/reference-r42/UniXNU`，磁盘位于 E:。最新工作树、镜像和缓存均保留。完整 core/runtime 归档重新下载并记录 SHA256；运行库的原始 commit 与完整 tree 相互验证。

GPU ABI 的 `NativeAdrenoABI.h`、`NativeAdrenoClient.h` 与参考 Adreno740 提交 `172f53f6cf47fb7ff537ae0fdb1ff617a29cd0e4` 比较无差异。本机编译时使用运行内核对应的头文件。显示 ABI 仅在隔离用户态头文件加入参考补丁的 `NGP_XR10=4` 标识，已有格式值和结构布局不变；本机内核仍只交接其支持的格式。保留参考前端禁用 extendedXR10 的能力声明，未据此声称 MRR 内核支持 XR10 交接。

不导入其他机器的设备树、GPU 电源、SMMU、固件、面板、按键或触摸配置；不换 boot 槽。候选包只写 preload。

## 本机验证与构建适配

- 发布 Metal 前必须通过参考版真实 GPU 测试：填充 1024 个字、计算 1024 个结果、64×64 三角形渲染回读。三者均通过才允许创建系统 Metal 设备。
- 测试提交未完成时，保留在途资源并返回失败，不再无期限等待或释放仍在使用的缓冲区。失败通过现有 MRR USB 日志接口完整回传。
- 独立可写缓存目录 `org.unixnu.metal.mrr.r42`，保留运行库版本和 Mesa 身份校验。
- 使用 Linux 交叉工具及已验证的 4 KiB 代码签名检查。Turnip 使用显式 iOS target 包装器，避免裁剪版 clang 的默认 target=unknown；测试 GLSL 使用 glslang，并由 spirv-val 检查。
- 沿用旧桥接脚本和真实旧运行库，不删除新版运行库的功能要求，不把当前字节操作实验混入参考 Mesa。
- 最终镜像由已校验 r41 副本替换 addon/trust 和版本参数生成。移除只适用于新栈实验的 `gpu-storage8-test=1`，加入 `diag=1` 用于首次真机合成验证。

## 验收口径

构建与前端语法检查不能证明 GPU 工作。最终审计检查 FAT 内容、EFI、菜单驱动、参数长度、原样内核/ADT、GPU addon、嵌入测试着色器、代码页摘要及信任覆盖。原始 Apple trust 模块必须逐字节保持一致。

真机需要看到 `REF42 PASS`、成功创建 Metal 设备、GPU_HANDOFF offers/done 持续增加，并结合 UI 流畅度观察；若失败，按 fill/compute/render/setup/pending 的具体结果继续定位。当前尚无 r42 真机结果。

## 构建与最终审计结果

- Turnip iOS：700/700 构建任务完成，Vulkan ICD 导出检查通过。
- Rust 桥接：release + fat LTO 构建成功，运行库补丁树 `091e0bb01dbdfab20b5eb17595c092650684cbee`。
- 前端编译、插件与 Turnip 的 4 KiB 代码页签名检查通过。
- 实际测试辅助类的资源生命周期检查 4/4：正常完成、fence 超时、fence device-lost、提交拒绝。
- `porting-record.py check`：15 个 area 通过。
- 最终 FAT/EFI/菜单/参数/ADT/签名/trust/测试 shader 回读通过。参数 762 字节，计入运行时追加上限为 921 字节。
- 镜像：`H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-reference-r42.img`，208 MiB。
- SHA256：`61958acb3787e0ded5c13e9b3e70741f8405880c731921808823f411a0559b67`。
- 审计报告为镜像旁的 `.img.verified.json`；当前 `hardware_execution=false`、`hardware_acceleration_verified=false`。

## 真机验证（2026-12-05）

用户重新进入 fastboot 后已仅刷 preload，设备序列号、kona 产品名、分区容量及镜像 SHA256 均核对通过。Sending/Writing 返回 OKAY，随后 reboot 返回 OKAY。刷入记录：`.scratch/r42-fastboot-flash.json`。

重启后 COM31 连续采集 240 秒：`.scratch/mrr-live-20261205-090724`。原始数据 436,719 字节，SHA256 `91ec3898dac5a5ea4a4bf8afa5deeb0eeab7dca6cc991f92d52e166b79fb4b70`。启动标记 `mrr-r42-reference`，GPU addon 6 个文件全部写入且无错误，7 次 STATUS 均返回 OK、usb=3、er=0。

已证明的进展：

- 真实测试 `REF42 PASS fill=1024 c=1024 tri=512 bad=0`。
- Metal 创建路径到达 `6814 → 6802 → 6803`；后续运行库统计显示系统绘制及提交活动。
- GPU_HANDOFF 从 0 增至 `offers=3 done=3 failed=0 abandoned=0`，证明系统画面实际走过 GPU 交接。
- GPU 提交最终 `sub 359/359`。backboardd、SpringBoard 与 USB 在采集结束时仍运行。

未解决的问题与证据边界：

- 启动期间 GPU 等待超时计数增至 `t3`，最长 commit-to-complete 为 20,425 ms；后半段交接计数停留在 3。尚未证明持续流畅出帧。
- mediaserverd 附近的一次额外资格测试在枚举阶段返回 `setup=4 vk=-3`，未执行计算，不能误读为此前通过的着色器回读失败。需要进一步核对多进程设备接入。
- 日志出现 `BinaryArchiveMiss`，属于带严格缓存选项的 pipeline 请求；有后续成功创建统计，不能仅凭该文本认定卡顿根因或直接绕过其语义。
- 触摸初始化成功且 errors=0，但此次记录未出现用户输入报告，仍待用户实际操作反馈。
- 最终镜像 `.verified.json` 是刷入前的静态审计，保留其 `hardware_execution=false` 标记；本节记录独立的真机结果，不把它改写为静态审计已证明全部加速功能。

结论：配套旧栈已让本机通过真实计算/渲染并完成少量系统画面 GPU 交接；卡顿与持续合成仍需修复。

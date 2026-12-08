# r36：A650 缓存一致性与 Metal 创建失败

## r35 实机现状

USB COM31 正常。插件进入且找到 Turnip，但 Vulkan device 创建失败；
`sub=3/3`、`GPU_HANDOFF offers=0 done=0`，仍是 CPU 合成。
错误被 `%.40s` 截断，不能认定内存问题就是唯一拒绝原因。
日志：`.scratch/mrr-live-20261205-003843/console.txt`。

## 原因和改动

1. A650 的 `native_adreno_io_coherent` 和 `native_adreno_owned_coherent` 均未启用。
   `NativeAdrenoUserClient::query` 不报告 OwnedCoherent，因此 Turnip 不枚举
   HOST_VISIBLE | HOST_COHERENT | HOST_CACHED 类型，低于 Metal 运行时的 Shared 内存要求。
   保留该要求，不修改 metal2vulkan，也不虚报硬件能力。
2. CPU view 缓存复用分支硬编码 `kIOMapInhibitCache`，与首次的默认缓存/写合并映射不一致。
   `View` 现在保存并复用原始 options；一致性 owned BO 直接映射自己的 descriptor，
   不创建禁用缓存的物理页别名。旧写合并路径也受益。
3. 在原有两轮用户客户端测试后、发布 accelerator 前，执行两轮缓存一致性验证。
   CPU 写入 dirty IB/目标缓存行，GPU 读取 IB 并写回目标，CPU 直接检查三项结果及未改哨兵；
   重复获取 view 必须返回同一 descriptor 和默认缓存 options。
   map/submit 的 cache-maintenance bypass 计数必须实际增长。
   成功才继续 Metal；失败关闭一致性开关并记录失败，不发布 Metal accelerator。
4. 插件失败详情保存在 telemetry rows 24–47（最多 1760 字符，超长显式标 truncated），
   不再只留下共同前缀。USB 同时输出 coherent 验证状态和用户 VM 拒绝阶段。

## 本机 Linux 来源

- `H:\matepad-linux\linux\drivers\gpu\drm\msm\adreno\a6xx_catalog.c:994`：
  A650 chip 0x06050002，HAS_CACHED_COHERENT。
- `...\adreno\adreno_device.c:237`：该 quirk 传入 has_cached_coherent。
- `H:\matepad-linux\linux\arch\arm64\boot\dts\qcom\sm8250.dtsi:3079`：GPU SMMU dma-coherent。
- `H:\matepad-linux\linux\drivers\gpu\drm\msm\msm_gem.c:467`：cached coherent BO 使用 IOMMU_CACHE。

这些来源支持采用缓存一致性映射；XNU 上是否成立由上述实机测试判断。
没有改 A650 时钟、电源、GMEM、UBWC、SMMU 地址；没有套用 A740 硬件参数。

## 验证与构建

- `.scratch/check-r36.py`：从实际源码提取 view 结构、复用分支、options 保存和 descriptor 选择条件，
  ASan/UBSan 验证默认缓存、写合并、禁用缓存三种映射重复返回属性不变；完整长错误回读与超长边界通过。
- Metal 前端完成 ARM64 iOS17 构建、4 KiB 页面签名校验；复用源身份匹配的未变 Rust bridge。
- plugin CDHash `ac804c225b7b7729f0685bd5ce78d67da723a545`；Turnip
  `b7c3e4916f77c2329b3744ebee0dff8a505ea547`。
- owner trust bundle SHA256 `44402dce47107f04fbbfd2a050ca104ca07a7b10216c6825c5cad36a41b20309`。
- 新 addon 六文件、8794232 bytes；包含 publish 标记，不含 daemon。
- 15 项 porting 检查、完整内核/payload 构建、最终新内核 168 项 ABI 检查和 FAT 回读校验全部通过。

构建在 E 盘 Recovery WSL，沿用最新缓存。r35 userspace 输入另存为
`UniXNU/build/adreno-metal-plugin-r35-preserved`；r35、r34-fixed、r33 镜像保留。
仅准备 preload，不涉及 boot、userdata。

## 实机验收

`GPU_COHERENT state=2 rounds=4/4 flags=1/1 bypass=3` 才表示一致性验证通过。
还必须继续看到真实 Metal device 创建、GPU 提交/完成增长，以及
`GPU_HANDOFF done` 随画面更新增长。构建和一致性测试通过均不等于 Metal 系统合成已成功。

## 最终产物和刷入

镜像：H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-coherent-r36.img
SHA256：d4d93aedf6e916911e37dcfa96e22c2d7545f331a4021209964fcd7b081a3613
208 MiB；参数 760 字节，含最大运行诊断 919 < 1000。完整回读报告为镜像旁 .verified.json。
内核 SHA256：951c8c9c4298583d8ab13c48505a98c837e007ccb483670e1448b646fe95a176。

2026-12-05 01:07 已识别设备 UDT6R21714000933 / kona，分区 preload 0x57800000。
只刷 preload：Sending 4.567s / Writing 1.297s OKAY，随后 reboot recovery OKAY。
刷入记录 .scratch/r36-fastboot-flash.json；USB 采集中 .scratch/mrr-live-20261205-010756/。
实机结果见下节。

## r36 实机结果（2026-12-05 01:09–01:12）

- COM31 连续采集 180 秒，269292 bytes，SHA256
  19e3baee8310998f9a52dff9e67e6df7f81e447550fae03dc585577d2032267d。
  HELLO 和 5 次 STATUS 均 OK，USB er/rxo/rej 都是 0。
- GPU_COHERENT state=2 rounds=4/4 view=1/1 flags=1/1 bypass=3；
  PUBLISH cached coherent ok，用户客户端 76/76 检查通过。
  这证明两轮 CPU dirty IB → GPU 执行/写回 → CPU 直接回读的缓存路径成立。
- 用户 VM created=4 destroyed=4 live=0 switch=0/0；mount busy 的 4 次来自
  四轮 kernel selftest 故意第二次 open 的 Busy 检查，不是用户 VM 创建失败证据。
- UEFI active,loaded,failed=24,1,0 error=none；SpringBoard pid27、backboardd pid57 运行。
  触摸 service=1/stage4。CPU copy=6/retired6；仍有 watchdogd SIGTRAP。
- 完整 PUB device 拒绝：runtime floor BelowFloor 的 missing 仅有
  VkPhysicalDeviceVulkan12Features.storageBuffer8BitAccess。
  缓存内存和时间戳不再列为缺项。
- 另一个 no-device 报告是 vkEnumeratePhysicalDevices ERROR_INITIALIZATION_FAILED；
  不能将它与 PUB device 的明确 floor 拒绝混为同一次调用。
- GPU sub=5/5（启动验证），GPU_HANDOFF offers=0 done=0。
  **缓存修复通过，Metal 系统合成仍未工作，不能宣称 GPU 加速成功或卡顿已解决。**

## 下一处已经定位到源代码

Mesa 固定源 85fda3b36405bcaea8bffc64aa4f2651dc90770d：
- tu_device.cc 的 storageBuffer8BitAccess 取自 props.storage_8bit；
  freedreno_devices.py 只在 A7xx 基础能力中启用该项，A650 未启用。
- ir3_a6xx.c 已有 8 位 typed SSBO 编码和全局 LDG/STG 实现，但不能仅凭源码存在就
  宣称 A650 的所有 byte access 正确；需要验证单字节、非对齐、向量、邻字节保留和边界行为。
- 现有 enable_ssbo_emulation 依赖 resbase（tu_device.cc 明确标为 7xx 起才有），
  tu_shader.cc 的 build_ssbo_size_from_resbase 不能直接用于 A650。
- 未修改这些 capability 字段，未降低 metal2vulkan floor，未构建/刷入 r37。
  后续应实现并验证 A650 可用的 byte-access lowering，或证明其现有 typed 路径可用后再发布能力。
# MRR-W29 GPU（Adreno 650）适配研究

- 研究日期：2026-11-28
- 证据：`H:\matepad-linux\docs\gpu-desktop-validation.md`、`docs\gpu-v23-validation.md`、`docs\mrr-config-snapshot-20261127.md`；gts7xlwifi README / `docs/drivers/adreno-metal.md`；Mesa `src/freedreno/`。

## 1. 硬件事实

| 项 | 值 |
| --- | --- |
| GPU | **Adreno 650**（SM8250-AC 集成） |
| Linux 频率 | 670 MHz（已验证） |
| 显示 | 驱动 KDE/Wayland，GPU 合成正常 |
| 固件 | Adreno GPU 固件（GMU/GFX），Linux 侧已加载 |
| 内存 | 与 DRAM 共享，需 SMMU/IOMMU 映射 |
| 现状 | Linux 可用；XNU 侧为零 |

## 2. gts7xlwifi 已经证明的路径

```text
iPadOS Metal
  └─ AdrenoMetal（MTLDevice）
       └─ metal2vulkan（Metal → Vulkan）
            └─ Turnip（Mesa Vulkan）
                 └─ Adreno650 XNU kext（内核态：固件/提交/内存/电源）
```

gts 的 README 明确 GPU 可用；`docs/drivers/adreno-metal.md` 说明：

- AdrenoMetal 发布 Metal 设备，AIR 经 metal2vulkan 编译 SPIR-V，Turnip 提交；
- 固件、电源投票、显示集成由板级提供；
- Turnip 选择 tile/system memory、concurrent binning；
- `tu-debug` 可调。

**结论：MRR 不需要“发明 Metal 驱动”，只需要移植 Adreno650 kext + 接 Turnip/AdrenoMetal。**

## 3. MRR 移植 Adreno650 kext 要改什么

| 项 | 说明 | 难度 |
| --- | --- | --- |
| GMU 固件 | 从 MRR 的 Linux 固件/厂商包取，版本要与 A650 匹配 | 中 |
| GPU 电源域/时钟 | MRR 的 `gpu`/`gmu` 节点、VDD/VDDA、时钟树 | 中 |
| SMMU | MRR 的 GPU SMMU 基址/中断/上下文 | 中高 |
| 内存 carveout | XNU 内存图要保留 GPU 可访问区，不能被 kernel 占用 | 高 |
| 显示 scanout | IOSurface/UBWC 与 OTM1901A 1600×2560 对齐 | 中 |
| 热/功耗 | 670 MHz 下的电压表、热节流 | 中 |
| Metal 用户空间 | 交叉编译 Turnip/AdrenoMetal 到 iPadOS，签名/信任 | 高 |

## 4. 分阶段验收

| 阶段 | 目标 | 判据 |
| --- | --- | --- |
| G0 | GPU kext 加载 | IOKit 出现 Adreno650 服务，固件加载成功，无 panic |
| G1 | 命令队列 | 能提交一个 clear，GPU 不 hang， fence 完成 |
| G2 | 显示 | clear 画面能扫出到面板 |
| G3 | Metal | `MTLDevice` 创建成功，能跑一个三角形 |
| G4 | 合成 | SpringBoard/锁屏用 GPU 渲染，UI 不撕裂 |
| G5 | 应用 | MobileNotes/PencilKit 等能拿到 Metal 设备 |

## 5. 主要风险

1. **GPU hang / SoC reset**：gts 文档提到“UI rotation re-layout still resets the SoC”；MRR 也可能遇到，需要 bisect。
2. **内存图**：XNU 的 DRAM 保留区与 GPU carveout 冲突会导致花屏/panic；这是 dby 只有 3 GB 可用的同类问题。
3. **固件版本**：GMU 固件与 A650 不匹配会直接挂；必须从 MRR 的 Linux 固件/厂商包取，不能拿 gts 的。
4. **用户空间签名**：Turnip/AdrenoMetal 是用户态 dylib/框架，iPadOS 对签名/信任有要求；gts 已有先例，但 MRR 要重新打包。
5. **显示格式**：MRR 是 LCD RGB888、60 Hz；gts 是 AMOLED 2800×1752。UBWC/tile、色彩管理要重调。

## 6. 结论

GPU 是“有明确参考、但工作量大”的子系统。**优先级应低于“锁屏 + 触摸”**：先用 GOP/CPU 渲染把系统跑起来，再移植 Adreno650 kext。只要 kext 能加载、能提交 clear，后面的 Turnip/AdrenoMetal 就是用户空间工程，不再是“从零逆向”。

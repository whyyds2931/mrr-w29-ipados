# Mesa（Freedreno / Turnip）研究报告

- 仓库：`https://gitlab.freedesktop.org/mesa/mesa`
- 分支 / commit：`main` / `f71656c6cd9d1a4fbf7ac840418785245b490107`
- 提交日期：2026-11-28
- 研究日期：2026-11-28
- 已核验路径：`src/freedreno`、`src/freedreno/vulkan`、`src/gallium/drivers/freedreno`、`src/freedreno/drm` 均存在（GitLab API `repository/tree` 200）。
- 定性：**用户空间图形栈参考；不是 XNU 内核驱动。**

## 1. Freedreno / Turnip 是什么

- **Freedreno**：Qualcomm Adreno GPU 的 Mesa 驱动家族，包含：
  - `src/freedreno/`：公用代码、寄存器定义、IR3 着色器编译器、设备信息；
  - `src/freedreno/vulkan/`：Turnip，Vulkan 驱动；
  - `src/gallium/drivers/freedreno/`：Gallium（OpenGL）驱动；
  - `src/freedreno/drm/`：Linux DRM/MSM 用户空间接口。
- **Turnip** 是 Vulkan 驱动，依赖内核 DRM/MSM 或自定义 UAPI 提交 GPU 工作。
- **IR3** 是 Adreno 的着色器 ISA 编译器；`ir3_compile` 等代码在 `src/freedreno/ir3/`。

## 2. 在 UniXNU 里的真实角色（gts7xlwifi 证据）

gts7xlwifi 的 GPU 不是“原生 Metal 驱动”，而是：

```text
iPadOS Metal 应用
  └─ AdrenoMetal（发布 MTLDevice）
       └─ metal2vulkan（Metal → Vulkan 翻译）
            └─ Turnip（Mesa Vulkan 驱动）
                 └─ Adreno650 XNU kext（内核态提交/内存/固件）
```

`docs/drivers/adreno-metal.md` 明确：

- “translates AIR through metal2vulkan, compiles SPIR-V with Turnip, and submits work to Adreno740”；
- `AdrenoMetal` 构建依赖 `UniXNU/metal2vulkan` fork（`development` 分支）；
- 源码修订与校验和钉在 `scripts/data/gpu-metal-vulkan-inputs.json`；
- 运行期用 Turnip 选择 tile/system memory、concurrent binning，`tu-debug` 控制。

所以 **Mesa 是 gts GPU 路径的用户空间后端**，不是可选项。

## 3. 对 MRR-W29 可复用的部分

| 内容 | 复用度 | 说明 |
| --- | --- | --- |
| IR3 着色器编译器 | **高** | Adreno 650 与 gts 同代；编译出的 ISA 可直接用 |
| Turnip Vulkan 运行时 | **高** | 同一 GPU 家族；需按 MRR 的 GPU ID/固件版本调整 |
| 寄存器/设备信息（`freedreno_dev_info`） | **高** | A650 的 GBIF/CP/RB/SP 配置可对照 |
| tiling/layout 知识 | **高** | 显示 scanout 的 UBWC/tile 格式与 GPU 渲染一致 |
| `src/freedreno/drm/` | **低** | 这是 Linux MSM UAPI；XNU 的 Adreno kext 有自己的提交接口 |
| Gallium/OpenGL 驱动 | **低** | iPadOS 不走 GL；除非移植 OpenGL 应用 |
| Mesa 的 X11/Wayland 集成 | **无** | iPadOS 没有 Wayland/X11 |

## 4. 不能直接复用的部分

- ❌ **Mesa 不是内核驱动。** 它不能替代 Adreno650 XNU kext；GPU 上电、GMU 固件、SMMU、时钟、电源投票、命令提交仍由 kext 做。
- ❌ **`src/freedreno/drm/` 是 Linux UAPI。** XNU 没有 DRM/MSM ioctl；需要把提交路径改写成 IOKit 接口。
- ❌ **Mesa 的窗口系统集成**（EGL/GLX/Wayland）在 iPadOS 不存在；AdrenoMetal 走的是 Metal 前端。
- ❌ **不能把 Mesa 编译成 kext。** 它是用户态库，许可证 MIT，但运行环境是 iPadOS 用户空间，需要交叉编译/签名。

## 5. MRR 的 GPU 路线建议

1. **先复用 gts 的 Adreno650 kext**：上电、GMU 固件、SMMU、命令队列、内存管理；把 MRR 的 GPU 频率/电压/电源域参数换进去。
2. **再复用 AdrenoMetal + Turnip**：用 gts 的 `metal2vulkan` 钉选版本，交叉编译 Turnip 到 iPadOS 用户空间；先用 `tu-debug` 确认能创建 device、提交一个 clear。
3. **最后接显示**：GPU 渲染到 IOSurface，`NativeLegacyDisplay`/GOP scanout 显示；UBWC/tile 格式要与 MRR 面板分辨率 1600×2560 对齐。
4. **验收判据**：`Metal` 设备创建成功、能跑一个三角形/clear、帧缓冲能显示、无 GPU hang；不是“Mesa 编译通过”。

## 6. 结论

Mesa/Freedreno 是 MRR GPU 路径的**用户空间后端**，不是“GPU 驱动”的全部。真正难的是 Adreno650 XNU kext（内核态），而 gts7xlwifi 已经把它做出来了；MRR 应移植那个 kext，再把 Turnip/AdrenoMetal 接上，而不是从 Mesa 重新发明内核驱动。

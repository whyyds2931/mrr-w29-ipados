# UniXNU-mrr_w29

Huawei MatePad Pro 10.8 (2021)，MRR-W29，Qualcomm SM8250-AC / kona，8 GiB / 128 GiB，
1600×2560。这是 **理论移植骨架**：配置、记录、设备树都写好了，凡是需要真机的取值一律标
`TODO` 并登记在 `porting.toml` 里，一个都没有猜。

## 现在能做什么

```sh
# 1) 结构校验（在 UniXNU 主检出里跑）
python3 scripts/porting-record.py check --device ../UniXNU-mrr_w29
# → mrr-w29: 15 structured areas checked

# 2) 配置自检
python3 -c "import tomllib;tomllib.load(open('board.toml','rb'))"
```

## 还不能做什么

`unixnu build` 会停在 kernel 阶段：`[kernel].archives` 只填了结构上必需的前半段，
`configs/mrr_w29_defconfig` 里所有依赖真机取证产物的开关都关着。这不是疏忽，是避免
"构建走到一半才报错"掩盖真正缺的东西。要变成可构建，需要按 `docs/02-驱动移植矩阵.md`
的顺序补齐。

## 硬件取值来源

| 值 | 来源 | 置信 |
| --- | --- | --- |
| preload 1,468,006,400 B（0x243E00-0x29B5FF） | 本机 GPT 实测 | 高 |
| patch 256 MiB，前 64 MiB FAT32 `MRR_ESP` | 分区 dump 解析 | 高 |
| userdata 0x31B600-0x1D455FF | 本机 GPT 实测 | 高 |
| 8 GiB 内存 | 真机 DT memory@80000000 三段 + /proc/iomem | 高 |
| 1+3+4 三簇 | 同型号 Geekbench + 真机 DT cpu-map | 高 |
| UFS stream 0x0e0/0x4e0 | 真机 DT ufshc@1d84000/iommus | 高 |
| chip_id 207 | 同 profile UniXNU-dby_w09 + 生成 ADT 回读 | 高 |
| 背光 RT8555 ×2：i2c-11/0x31/GPIO10 + i2c-2/0x31/GPIO154 | 真机 `mrr_rt8555` 模块 + i2cdetect/i2cget | 已真机确认（上限 910） |

## 目录

```text
board.toml            板级描述（format 2）
porting.toml          15 个 area 的移植记录
feeds.toml            sm8250 / NativeUfs-alioth / ArmCpu 三条钉选
configs/mrr_w29_defconfig
dts/mrr_w29.dts       只开 CPU + 内存 + UFS，其余带原因 disabled
patches/xnu/series    空（首批不需要本板专属补丁）
package/              已放入 RT8555 双引擎背光（MrrRt8555Backlight.cpp / BacklightProbe.cpp / GeniI2c.*）
scripts/              待填（构建配方）
```

## 下一步（按顺序，不要跳）

1. 真机 dump `/proc/device-tree` 与 `/proc/iomem` → 填 `board.toml` 的 6 个 TODO。
2. `payload` 卷先只放 EFI（已验证能到菜单），确认 preload 这条链。
3. 产 `kernel.macho` + `kernel.macho.adt`，切 `native-ufs-root=1`。
4. 触摸 / 背光 / 音频，见 `docs/02-驱动移植矩阵.md`。

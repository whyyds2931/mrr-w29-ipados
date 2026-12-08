# AGENTS

本仓是 MRR-W29 的 UniXNU 设备仓库骨架。

## 硬规则

- 任何硬件取值都必须带来源（本机实测 / 参考机 / 公开证据 / TODO），不允许"看起来对"。
- `board.toml` 的 `payload.dram_size` 与 `dts` 的 `memory reg` 必须逐字节相等。
- 改动任何文件后跑 `python3 scripts/porting-record.py check --device .`，并在对应 area 的
  `findings` 里写为什么改。
- 触摸不要选 `ShengHidInput`：它的目录依赖会拉进 `ShengNovatekTouch`，本板没有那颗芯片。
- 不刷 `userdata`：那里是现有 Arch Linux 根镜像。

## 参考

- 设备仓规范：UniXNU `docs/porting/device-repository.md`
- 驱动三层与匹配：`docs/porting/driver-development.md`
- 同厂商同 SoC 的完成品：`UniXNU-dby_w09`

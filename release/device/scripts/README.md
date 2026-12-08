# scripts/

构建配方目录。现在是空的：`[kernel].archives` 只填了前半段，对应的脚本还没到位。

必须从 dby_w09 拷（顺序即依赖顺序）：

- `build-xnu-4k-baseline.sh`（内核构建主脚本，读 `CONFIG_XNU_*` 环境变量）
- `build-software-aes-bindings.py`、`build-storage-bindings.py`
- `build-platform-power.py`（`_sheng_pmgr_run`）
- `build-gop-legacy-display.py`、`build-boot-progress.py`、`build-link-stubs.py`
- `check-dby_w09.py` → 改成本板的 `check-mrr-w29.py`（板级前置检查）

规则：脚本查找顺序是 core → soc → device，只有本板独有的才放这里。

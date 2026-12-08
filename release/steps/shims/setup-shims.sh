#!/usr/bin/env bash
# 重建 WSL/Linux 侧工具链兼容层。
# 原 ~/ipados-research/.shim 已随构建环境删除，此脚本用于在新环境还原。
#
# 用法：
#   bash setup-shims.sh ~/ipados-research/.shim
#   export PATH=$HOME/ipados-research/.shim/payload:$HOME/ipados-research/.shim:$PATH
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:-$HOME/ipados-research/.shim}"

mkdir -p "$DEST/payload"

# xcrun：把 macOS 专有参数映射到 Linux 等价物（-dynamiclib → -shared，丢弃无效 -isysroot）
install -m 0755 "$HERE/xcrun" "$DEST/xcrun"

# llvm-objcopy：Ubuntu 版只支持 ELF，这里换成 Mach-O 段/符号修补实现
install -m 0755 "$HERE/llvm-objcopy" "$DEST/llvm-objcopy"

# python3：主仓脚本需要 tomllib（3.11+）
ln -sfn "$(command -v python3.11 || echo /usr/bin/python3.11)" "$DEST/python3"

# payload 阶段需要真实 objcopy（-O binary 处理 ELF），必须在 PATH 中先于上面的 MachO 版
ln -sfn "$(command -v llvm-objcopy.real || echo /usr/bin/llvm-objcopy)" "$DEST/payload/llvm-objcopy"
ln -sfn "$(command -v llvm-objcopy.real || echo /usr/bin/llvm-objcopy)" "$DEST/payload/objcopy"

echo "shims 已安装到: $DEST"
echo "export PATH=$DEST/payload:$DEST:\$PATH"

#!/usr/bin/env python3
# Phase 1: disable legacy display to get the root-switch kernel built and
# flashed. Legacy display is post-lockscreen (backboardd needs it); root mount
# does not depend on it. MRR lacks the dby board-probe suite that the display
# recipe hard-requires. Re-enable in phase 2 once the board kit is ported.
from pathlib import Path

dev = Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29')
dc = dev / 'configs/mrr_w29_defconfig'
bt = dev / 'board.toml'

# 1. defconfig: comment out the display switch
t = dc.read_text(encoding='utf-8')
if 'CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y' in t and '# CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y' not in t:
    t = t.replace('CONFIG_XNU_NATIVE_LEGACY_DISPLAY=y',
                  '# CONFIG_XNU_NATIVE_LEGACY_DISPLAY is not set  # PHASE1: board-probe suite missing; re-enable in phase 2', 1)
    dc.write_text(t, encoding='utf-8')
    print('defconfig: display disabled')
else:
    print('defconfig: display already disabled')

# 2. board.toml: remove the build-gop-legacy-display.py archive step (and its comments stay)
t = bt.read_text(encoding='utf-8')
line = '  "build-gop-legacy-display.py",\n'
if line in t:
    t = t.replace(line, '  # PHASE1: build-gop-legacy-display.py deferred (board-probe suite missing)\n', 1)
    bt.write_text(t, encoding='utf-8')
    print('board.toml: display archive step removed')
else:
    print('board.toml: display archive step already removed')

#!/usr/bin/env python3
# MRR uses core's build-gop-legacy-display.py, which stops the generated
# OriginalLegacyFramebufferABI.h right after the class static_assert. The
# NativeLegacyDisplay.cpp driver needs more constants there (kRequestSurfaces,
# NATIVE_LEGACY_LEAVES, kLegacyVsyncClients, OriginalLegacySwapRequest). Those
# offsets belong to the unchanged original IOMobileFramebufferLegacy of the
# same iPadOS 17.7.11 image, so copy the block from gts7xlwifi's script
# (a de-coupled board version that reached the lockscreen) into MRR's
# device-override script.
from pathlib import Path

core = Path('/home/whyyds/ipados-research/repos/UniXNU/scripts/build-gop-legacy-display.py')
dev = Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/scripts/build-gop-legacy-display.py')
gts = Path('/home/whyyds/ipados-research/repos/UniXNU-gts7xlwifi/scripts/build-gop-legacy-display.py')

t = core.read_text(encoding='utf-8')
g = gts.read_text(encoding='utf-8')

# Extract the gts block between the class static_assert and write_synced().
anchor = "header += '};\\nstatic_assert(sizeof(IOMobileFramebufferLegacy)==0x18a0,\"Actual original instance extent\");\\n'"
gi = g.index(anchor)
g_block = g[gi + len(anchor): g.index('write_synced(', gi)]
assert 'kRequestSurfaces' in g_block and 'NATIVE_LEGACY_LEAVES' in g_block and 'kLegacyVsyncClients' in g_block

# MRR core has the same anchor but uses write_text on the next line.
mi = t.index(anchor)
insert_at = mi + len(anchor)
# Convert gts's "header += (...)" python lines into MRR-compatible ones: they
# are plain python string appends, so they work as-is; only write_synced differs.
t = t[:insert_at] + '\n' + g_block.rstrip() + '\n' + t[insert_at:]
dev.write_text(t, encoding='utf-8')
print('wrote device-override display script:', dev, len(t), 'bytes')
for sym in ('kRequestSurfaces', 'NATIVE_LEGACY_LEAVES', 'kLegacyVsyncClients'):
    print(' ', sym, 'present:', sym in t)

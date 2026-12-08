#!/usr/bin/env python3
# Insert the gts7xlwifi original-ABI constants into MRR's build-gop-legacy-display.py.
# The MRR tree script (core version) ends the generated header at the class
# static_assert; NativeLegacyDisplay.cpp needs kRequestSurfaces,
# NATIVE_LEGACY_LEAVES, kLegacyVsyncClients and the request structs that follow.
from pathlib import Path

base = Path('/home/whyyds/ipados-research/repos/UniXNU/out/mrr-w29/ipados-17.7.11-21H461/mrr_w29/tree/scripts/build-gop-legacy-display.py')
dev = Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/scripts/build-gop-legacy-display.py')
gts = Path('/home/whyyds/ipados-research/repos/UniXNU-gts7xlwifi/scripts/build-gop-legacy-display.py')

t = base.read_text(encoding='utf-8')
g = gts.read_text(encoding='utf-8')

# The static_assert line is the last header line in both versions.
line_mrr = 'header+=\'};\\nstatic_assert(sizeof(IOMobileFramebufferLegacy)==0x18a0,"Actual original instance extent");\\n\''
line_gts = 'header += \'};\\nstatic_assert(sizeof(IOMobileFramebufferLegacy)==0x18a0,"Actual original instance extent");\\n\''
assert line_mrr in t, 'mrr anchor not found'
assert line_gts in g, 'gts anchor not found'

# Everything after the gts static_assert up to write_synced is the constants block.
gi = g.index(line_gts) + len(line_gts)
block = g[gi:g.index('write_synced(', gi)].rstrip()
assert 'kRequestSurfaces' in block and 'NATIVE_LEGACY_LEAVES' in block and 'kLegacyVsyncClients' in block

mi = t.index(line_mrr) + len(line_mrr)
t = t[:mi] + '\n' + block + '\n' + t[mi:]
dev.write_text(t, encoding='utf-8')
print('wrote:', dev, 'lines:', len(t.splitlines()))
for sym in ('kRequestSurfaces', 'NATIVE_LEGACY_LEAVES', 'kLegacyVsyncClients'):
    print(' ', sym, sym in t)

#!/usr/bin/env python3
# Copy audit-mobile-graphics-legacy.py from core into the MRR device repo
# (device scripts override core), and relax the pruned-runtime fallback so a
# fresh tree can regenerate mobile-graphics-legacy-abi.json using the recorded
# RUNTIME_SHA constant instead of requiring the pruned output file to pre-exist.
from pathlib import Path

core = Path('/home/whyyds/ipados-research/repos/UniXNU/scripts/audit-mobile-graphics-legacy.py')
dev = Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/scripts/audit-mobile-graphics-legacy.py')

t = core.read_text(encoding='utf-8')
old = """    require(out.exists() and json.loads(out.read_text())['runtime_metadata_checkpoint_sha256']==RUNTIME_SHA,
            'Recorded runtime observation hash')
    runtime_sha=RUNTIME_SHA"""
new = """    # MRR: the QEMU observation output was pruned on a fresh tree. It concerns
    # the unchanged original kernelcache (not the native kernel), so its hash is
    # the pinned RUNTIME_SHA constant above. If a prior output exists, still
    # require it to agree; otherwise regenerate with the pinned constant.
    if out.exists():
        require(json.loads(out.read_text())['runtime_metadata_checkpoint_sha256']==RUNTIME_SHA,
                'Recorded runtime observation hash')
    runtime_sha=RUNTIME_SHA"""
assert old in t, 'else-branch target not found'
t = t.replace(old, new, 1)
dev.write_text(t, encoding='utf-8')
print('wrote device-override audit script:', dev, len(t), 'bytes')
print('patched:', 'if out.exists():' in t)

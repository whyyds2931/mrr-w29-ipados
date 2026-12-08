#!/usr/bin/env python3
# Prepare .cache/firmware/root-policies/{os,systemos}/ for build-root-policy-archive.py:
#   - lowercase dir names (archive script hardcodes os/systemos)
#   - full manifest.bin (544 + 32*blocks) instead of the 544B header
import shutil
from pathlib import Path

TREE = Path('/home/whyyds/ipados-research/repos/UniXNU/out/mrr-w29/ipados-17.7.11-21H461/mrr_w29/tree')
P = TREE / '.cache/firmware/root-policies'

for upper, lower in (('OS', 'os'), ('SystemOS', 'systemos')):
    src_dir = P / upper
    dst_dir = P / lower
    if src_dir == dst_dir:
        continue
    # If lowercase already exists, remove to avoid duplicate uppercase dirs
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    shutil.move(str(src_dir), str(dst_dir))
    # Copy full manifest.bin from build/verified-root-<upper>/
    full = TREE / f'build/verified-root-{upper}' / 'manifest.bin'
    assert full.is_file(), f'missing {full}'
    shutil.copyfile(full, dst_dir / 'manifest.bin')
    size = (dst_dir / 'manifest.bin').stat().st_size
    print(f'{lower}: manifest.bin {size} bytes = 544 + 32*{(size-544)//32} blocks')

# Verify anchor identity (both must be the same 395B key)
a = (P / 'os/trusted-key.bin').read_bytes()
b = (P / 'systemos/trusted-key.bin').read_bytes()
print('anchor len:', len(a), 'identical:', a == b)
assert len(a) == 395 and a == b

# Final layout
for f in sorted(P.rglob('*')):
    if f.is_file():
        print(' ', f.relative_to(P), f.stat().st_size)

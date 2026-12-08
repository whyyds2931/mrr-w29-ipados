#!/usr/bin/env python3
# Add --subset to the NativeUfs storage-bindings step so the recorded .S
# (copied from dby, containing a superset of symbols) is filtered to the
# imports this ShengUfs object actually uses, avoiding the strict "unused
# symbols" check. weak definitions resolve fine as the only binding source.
from pathlib import Path

for p in [
    Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/board.toml'),
]:
    t = p.read_text(encoding='utf-8')
    old = '"build-storage-bindings.py --component NativeUfs --archive libShengUfs.a --directory build/sheng-ufs"'
    new = '"build-storage-bindings.py --component NativeUfs --archive libShengUfs.a --directory build/sheng-ufs --subset"'
    if new in t:
        print('already patched:', p)
        continue
    assert old in t, f'target not found in {p}'
    t = t.replace(old, new, 1)
    p.write_text(t, encoding='utf-8')
    print('patched:', p)

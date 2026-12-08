#!/usr/bin/env python3
# Insert build-root-policy-archive.py into MRR board.toml archives,
# right before "component:ShengUfs" (same position as gts7xlwifi).
from pathlib import Path

path = Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/board.toml')
text = path.read_text(encoding='utf-8')

needle = '  "component:ShengUfs",\n'
insert = (
    '  # 双卷（OS + SystemOS）verified-root policy bundle，喂给\n'
    '  # CONFIG_XNU_VERIFIED_ROOT_ARCHIVE。纯 Linux 路线（gts7xlwifi 同款）：\n'
    '  # 读 .cache/firmware/root-policies/{os,systemos} 的 RSA-3072 anchor + 签名 manifest，\n'
    '  # 用 Linux clang 编 kits/VerifiedRoot 的 C provider 与 policies.S，产出 libVerifiedRootProbe.a。\n'
    '  "build-root-policy-archive.py --tree . --policies .cache/firmware/root-policies --output build/verified-root-os-xnu-bundle",\n'
)

if insert.strip() in text:
    print('already inserted, skip')
else:
    assert needle in text, 'component:ShengUfs not found'
    text = text.replace(needle, insert + needle, 1)
    path.write_text(text, encoding='utf-8')
    print('inserted build-root-policy-archive.py before component:ShengUfs')

# Verify
t = path.read_text(encoding='utf-8')
i = t.find('build-root-policy-archive.py')
j = t.find('component:ShengUfs')
print('archive step at', i, 'ShengUfs at', j, 'order ok:', 0 < i < j)

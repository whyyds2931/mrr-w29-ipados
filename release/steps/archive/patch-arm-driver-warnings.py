#!/usr/bin/env python3
# Device-override build-arm-driver.py: add -Wno-self-assign / -Wno-parentheses-equality
# for NativeLegacyDisplay, since clang-24 reports these on XNU headers (vm_param.h,
# queue.h) and -Werror turns them fatal. Only the display component is affected.
from pathlib import Path

core = Path('/home/whyyds/ipados-research/repos/UniXNU/scripts/build-arm-driver.py')
dev = Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/scripts/build-arm-driver.py')

t = core.read_text(encoding='utf-8')
old = "if component in ('NativeLegacyDisplay','NativeHidInput'):\n    command += ['-I', str(out)]"
new = ("if component in ('NativeLegacyDisplay','NativeHidInput'):\n"
       "    command += ['-I', str(out)]\n"
       "if component == 'NativeLegacyDisplay':\n"
       "    # clang-24 flags -Wself-assign/-Wparentheses-equality inside XNU headers\n"
       "    # (vm_param.h, queue.h); -Werror would make them fatal. dby's clang did not.\n"
       "    command += ['-Wno-self-assign', '-Wno-parentheses-equality']")
assert old in t, 'target not found'
t = t.replace(old, new, 1)
dev.write_text(t, encoding='utf-8')
print('wrote device-override build-arm-driver.py:', dev)
print('patched:', '-Wno-self-assign' in t)

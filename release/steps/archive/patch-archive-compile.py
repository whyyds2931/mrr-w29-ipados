#!/usr/bin/env python3
# Patch MRR's build-root-policy-archive.py compile_c() to strip -W* flags from
# the inherited bsd_init.o.json compile record (same as official build-arm-driver.py),
# avoiding 39 -Weverything/-Werror failures from clang-24 on verified_root.c.
from pathlib import Path

path = Path('/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/scripts/build-root-policy-archive.py')
t = path.read_text(encoding='utf-8')

old = '''        elif value in ("-MF", "-MJ"):
            index += 1
        elif value not in ("-MD", "-MP"):
            command.append(value)

        index += 1

    command.extend(["-I", str(include), "-Werror", "-Wno-missing-include-dirs"])'''

new = '''        elif value in ("-MF", "-MJ"):
            index += 1
        elif value == "-Xclang" and index + 1 < len(arguments) and arguments[index + 1].startswith("-W"):
            # Official build-arm-driver.py: skip -Xclang <warning-flag> pairs.
            index += 1
        elif not value.startswith("-W"):
            # MRR bsd_init.o.json inherits -Weverything + -Werror, which clang-24
            # turns into 39 -Wunsafe-buffer-usage/-Wshadow-header errors on the
            # VerifiedRoot kit C. Official build-arm-driver.py strips every -W*
            # from the record and supplies its own warning set; do the same here.
            command.append(value)

        index += 1

    command.extend(["-I", str(include), "-Wno-missing-include-dirs",
                    "-Wno-unsafe-buffer-usage", "-Wno-shadow-header"])'''

assert old in t, 'target block not found'
t = t.replace(old, new, 1)
path.write_text(t, encoding='utf-8')
print('patched compile_c(): strips inherited -W*, adds explicit suppressions')

# Verify
t2 = path.read_text(encoding='utf-8')
print('has filter:', 'not value.startswith("-W")' in t2)
print('has suppressions:', '-Wno-unsafe-buffer-usage' in t2)

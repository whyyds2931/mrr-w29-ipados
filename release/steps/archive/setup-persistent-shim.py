#!/usr/bin/env python3
# Create a PERSISTENT shim dir at ~/ipados-research/.shim containing:
#   xcrun        - macOS-only clang flag adapter (-dynamiclib -> -shared, drop -isysroot)
#   python3      - symlink to python3.11 (tomllib)
#   llvm-objcopy - minimal MachO patcher for late-archive recipes
# Build commands must use: PATH=~/ipados-research/.shim:$PATH
from pathlib import Path

SHIM = Path.home() / 'ipados-research/.shim'
SHIM.mkdir(parents=True, exist_ok=True)

xcrun = '''#!/bin/bash
# Local xcrun wrapper: normalize macOS-only clang flags for Linux clang.
set -u
case "$1" in
  --show-sdk-path|--show-sdk-version|--show-sdk-build-version|--show-sdk-platform-path|--show-sdk-platform-version|--version|-find|--find|-f)
    exec /usr/bin/xcrun "$@" ;;
esac
if [ "$1" != "clang" ] && [ "$1" != "clang++" ]; then exec /usr/bin/xcrun "$@"; fi
tool="$1"; shift
args=(); i=0; n=$#
while [ $i -lt $n ]; do
  a="$1"
  case "$a" in
    -dynamiclib) args+=("-shared"); shift; i=$((i+1)) ;;
    -isysroot)
      if [ $# -ge 2 ] && [ -d "$2" ]; then args+=("-isysroot" "$2"); shift 2; i=$((i+2))
      else shift 2; i=$((i+2)); fi ;;
    *) args+=("$a"); shift; i=$((i+1)) ;;
  esac
done
exec /usr/bin/xcrun "$tool" "${args[@]}"
'''
(SHIM / 'xcrun').write_text(xcrun)
(SHIM / 'xcrun').chmod(0o755)

py = SHIM / 'python3'
if py.is_symlink() or py.exists():
    py.unlink()
py.symlink_to('/usr/bin/python3.11')

objcopy = r'''#!/usr/bin/env python3
"""Minimal llvm-objcopy shim implementing the two MachO edits UniXNU late-archives need."""
import struct, sys, subprocess
from pathlib import Path

def parse_args(argv):
    remove, globalize, src, dst = [], [], None, None
    for a in argv:
        if a.startswith('--remove-section='): remove.append(a.split('=',1)[1])
        elif a.startswith('--globalize-symbol='): globalize.append(a.split('=',1)[1])
        elif a.startswith('-'): pass
        elif src is None: src = a
        else: dst = a
    return remove, globalize, Path(src) if src else None, Path(dst) if dst else None

def is_arm64_macho(data):
    if len(data) < 32: return False
    magic, cpu, subtype = struct.unpack_from('<III', data, 0)
    return (magic, cpu, subtype) == (0xfeedfacf, 0x100000c, 0)

def patch(data, remove, globalize):
    count, size = struct.unpack_from('<II', data, 16)
    off, symtab, seg_sections = 32, None, []
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', data, off)
        if cmd == 0x19:
            segname = data[off+8:off+24].rstrip(b'\0').decode()
            nsects = struct.unpack_from('<I', data, off+64)[0]
            for i in range(nsects):
                sa = off + 72 + 80*i
                sectname = data[sa:sa+16].rstrip(b'\0').decode()
                seg_sections.append((segname, sectname, sa))
        elif cmd == 0x2:
            symtab = off
        off += length
    if globalize:
        assert symtab is not None, 'no LC_SYMTAB'
        symoff, nsyms, stroff, strsize = struct.unpack_from('<IIII', data, symtab+8)
        strings = data[stroff:stroff+strsize]
        want, found = set(globalize), set()
        for i in range(nsyms):
            ent = symoff + i*16
            strx, kind = struct.unpack_from('<IB', data, ent)
            end = strings.find(b'\0', strx)
            if end < 0: continue
            name = strings[strx:end].decode(errors='replace')
            if name in want:
                data[ent+4] = kind | 0x01
                found.add(name)
        assert not (want - found), f'symbols not found: {sorted(want-found)}'
    for spec in remove:
        seg, sect = spec.split(',',1) if ',' in spec else ('', spec)
        hits = [sa for g,s,sa in seg_sections if s==sect and (not seg or g==seg)]
        assert hits, f'section not found: {spec}'
        for sa in hits:
            struct.pack_into('<QQ', data, sa+32, 0, 0)  # section_64 addr,size -> 0
    return data

def main():
    remove, globalize, src, dst = parse_args(sys.argv[1:])
    if not src or not dst or not is_arm64_macho(src.read_bytes()):
        real = '/usr/bin/llvm-objcopy'
        sys.exit(subprocess.run([real, *sys.argv[1:]]).returncode)
    data = bytearray(src.read_bytes())
    dst.write_bytes(patch(data, remove, globalize))
    print(f'objcopy-shim: globalized {globalize}, removed {remove}', file=sys.stderr)

if __name__ == '__main__': main()
'''
(SHIM / 'llvm-objcopy').write_text(objcopy)
(SHIM / 'llvm-objcopy').chmod(0o755)

print('shim dir:', SHIM)
for f in sorted(SHIM.iterdir()):
    print(' ', f.name, '->' if f.is_symlink() else '', f.stat().st_size)

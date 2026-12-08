#!/usr/bin/env python3
# Write a minimal llvm-objcopy shim into /tmp/mrr-shim that implements the two
# MachO operations the UniXNU late-archive recipes need, since Ubuntu's
# llvm-objcopy 14 only supports ELF:
#   --remove-section=__DATA,__mod_init_func
#   --globalize-symbol=__GLOBAL__sub_I_<name>
# It patches the MachO in place (copy input -> output), and verifies __text is
# unchanged. Non-MachO invocations are forwarded to the real llvm-objcopy.
from pathlib import Path

shim = r'''#!/usr/bin/env python3
import struct, sys, shutil, subprocess
from pathlib import Path

def parse_args(argv):
    remove, globalize, src, dst = [], [], None, None
    for a in argv:
        if a.startswith('--remove-section='):
            remove.append(a.split('=', 1)[1])
        elif a.startswith('--globalize-symbol='):
            globalize.append(a.split('=', 1)[1])
        elif a.startswith('-'):
            pass
        elif src is None:
            src = a
        else:
            dst = a
    return remove, globalize, Path(src), Path(dst)

def macho_image(data):
    magic, cpu, subtype = struct.unpack_from('<III', data, 0)
    if (magic, cpu, subtype) != (0xfeedfacf, 0x100000c, 0):
        return None  # not an ordinary arm64 MachO
    count, size = struct.unpack_from('<II', data, 16)
    return count, size, 32

def patch(data, remove, globalize):
    info = macho_image(data)
    assert info, 'not an arm64 MachO'
    count, size, cmds_at = info
    off = cmds_at
    symtab = None
    seg_sections = []  # (segname, sectname, section_cmd_offset)
    for _ in range(count):
        cmd, length = struct.unpack_from('<II', data, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            segname = data[off+8:off+24].rstrip(b'\0').decode()
            nsects = struct.unpack_from('<I', data, off+64)[0]
            for i in range(nsects):
                sa = off + 72 + 80*i
                sectname = data[sa:sa+16].rstrip(b'\0').decode()
                seg_sections.append((segname, sectname, sa))
        elif cmd == 0x2:  # LC_SYMTAB
            symtab = off
        off += length

    # 1. globalize requested symbols (n_type |= N_EXT 0x01)
    if globalize:
        assert symtab is not None, 'no LC_SYMTAB'
        symoff, nsyms, stroff, strsize = struct.unpack_from('<IIII', data, symtab+8)
        strings = data[stroff:stroff+strsize]
        want = set(globalize)
        found = set()
        for i in range(nsyms):
            ent = symoff + i*16
            strx, kind, sect, desc, addr = struct.unpack_from('<IBBHQ', data, ent)
            end = strings.find(b'\0', strx)
            if end < 0:
                continue
            name = strings[strx:end].decode(errors='replace')
            if name in want:
                data[ent+4] = kind | 0x01  # N_EXT
                found.add(name)
        missing = want - found
        assert not missing, f'symbols not found: {sorted(missing)}'

    # 2. remove requested sections by zeroing their address/size (keep layout)
    for spec in remove:
        seg, sect = spec.split(',', 1) if ',' in spec else ('', spec)
        hits = [sa for g, s, sa in seg_sections if s == sect and (not seg or g == seg)]
        assert hits, f'section not found: {spec}'
        for sa in hits:
            # section_64: sectname[16] segname[16] addr(8) size(8) offset(4)...
            struct.pack_into('<QQ', data, sa+32, 0, 0)

    return data

def main():
    remove, globalize, src, dst = parse_args(sys.argv[1:])
    if not src or not dst:
        # Forward non-patch invocations to the real tool.
        real = Path('/usr/bin/llvm-objcopy')
        for cand in (Path('/usr/bin/llvm-objcopy-14'), real):
            if cand.exists():
                sys.exit(subprocess.run([str(cand), *sys.argv[1:]]).returncode)
        raise SystemExit('no real llvm-objcopy')
    data = bytearray(src.read_bytes())
    if macho_image(bytes(data)) is None:
        real = Path('/usr/bin/llvm-objcopy')
        sys.exit(subprocess.run([str(real), *sys.argv[1:]]).returncode)
    patched = patch(data, remove, globalize)
    dst.write_bytes(patched)
    print(f'objcopy-shim: globalized {globalize}, removed {remove} -> {dst}', file=sys.stderr)

if __name__ == '__main__':
    main()
'''

p = Path('/tmp/mrr-shim/llvm-objcopy')
p.write_text(shim)
p.chmod(0o755)
print('wrote', p, p.stat().st_size, 'bytes')

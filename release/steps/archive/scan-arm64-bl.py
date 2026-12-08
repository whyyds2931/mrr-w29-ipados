#!/usr/bin/env python3
import struct
import sys

blob = open(sys.argv[1], "rb").read()
target = int(sys.argv[2], 0)
magic, _, _, _, commands, _, _, _ = struct.unpack_from("<IiiIIIII", blob)
if magic != 0xFEEDFACF:
    raise SystemExit("not a little-endian Mach-O 64 image")

offset = 32
matches = []
for _ in range(commands):
    command, size = struct.unpack_from("<II", blob, offset)
    if command == 0x19:
        _, _, _, vmaddr, _, fileoff, filesize, _, initprot, _, _ = struct.unpack_from(
            "<II16sQQQQiiII", blob, offset
        )
        if initprot & 4:
            for at in range(fileoff, fileoff + filesize - 3, 4):
                instruction = struct.unpack_from("<I", blob, at)[0]
                if instruction >> 26 != 0b100101:
                    continue
                immediate = instruction & 0x03FFFFFF
                if immediate & 0x02000000:
                    immediate -= 0x04000000
                pc = vmaddr + at - fileoff
                if pc + (immediate << 2) == target:
                    matches.append(pc)
    offset += size

print("\n".join(hex(value) for value in matches))
print(f"count={len(matches)}")

# SPDX-License-Identifier: MIT
"""Assemble the optimized scanout AIR without rebuilding the unchanged Rust runtime."""
from pathlib import Path
import subprocess, shutil
root=Path(__file__).resolve().parents[1]
source=root/'drivers/AdrenoMetal/shaders/scanout_opaque4.ll'
out=root/'build/turnip-smoke'
out.mkdir(parents=True,exist_ok=True)
air=out/'scanout_opaque4.air'
subprocess.run([shutil.which('llvm-as') or '/usr/lib/llvm-21/bin/llvm-as',str(source),'-o',str(air)],check=True)
data=air.read_bytes()
text='#pragma once\nstatic const unsigned char kScanoutOpaque4Air[] = {\n'
text+='\n'.join(','.join('0x%02x'%b for b in data[i:i+16])+',' for i in range(0,len(data),16))
text+='\n};\n'
(out/'ScanoutOpaque4Air.h').write_text(text)

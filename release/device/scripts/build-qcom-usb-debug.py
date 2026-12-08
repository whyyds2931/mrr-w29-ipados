#!/usr/bin/env python3
"""Build libQcomXnuUsbDebug.a for the MRR-W29 kernel link.

The module is kept inside the device kit (package/QcomXnuUsbDebug), so the
assembled tree sees it at kits/mrr_w29/QcomXnuUsbDebug. Its own build.py consumes
the real compile record produced by the current XNU build, so the archive uses
the same ABI and flags as the kernel that will link it.

This wrapper only exists because the module writes its evidence to tmp/ or
.cache/; the kernel link expects the archive at build/qcom-usb-debug.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
candidates = [
    ROOT / "kits" / "mrr_w29" / "QcomXnuUsbDebug",
    ROOT / "package" / "QcomXnuUsbDebug",
]
module = next((path for path in candidates if (path / "scripts" / "build.py").is_file()), None)
if module is None:
    raise SystemExit("missing QcomXnuUsbDebug module in kits/mrr_w29 or package")

record = ROOT / "build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/pexpert/DEVELOPMENT/pe_kprintf.o.json"
cache = ROOT / ".cache" / "qcom-usb-debug"
out = ROOT / "build" / "qcom-usb-debug"

if not record.is_file():
    raise SystemExit(f"missing XNU compile record: {record}")

subprocess.run([
    sys.executable, "-B", str(module / "scripts" / "build.py"),
    "--compile-record", str(record),
    "--soc", "soc/Sm8250Mrr.h",
    "--output", str(cache),
    "--replace",
], cwd=module, check=True)

out.mkdir(parents=True, exist_ok=True)
archive = cache / "libQcomXnuUsbDebug.a"
shutil.copy2(archive, out / archive.name)
print(out / archive.name)

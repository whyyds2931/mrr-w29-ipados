"""Assemble the r30 preload image from only the fresh r30 build outputs."""

import hashlib
import shutil
import subprocess
from pathlib import Path


BUILD = Path(
    "/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/"
    "mrr-w29/ipados-17.7.11-21H461/mrr_w29"
)
TASK = Path("/mnt/h/matepad-linux/port/MRR-W29-iPadOS")
OUTPUT = Path("/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-r30.img")
SOURCE_PAYLOAD = BUILD / "payload/payload.img"
UNIXNU = BUILD / "package/Build/Out/AARCH64-DEBUG/UniXNU.efi"
DARWINBOOT = BUILD / "tree/build/DarwinBoot/DEBUG_CLANGPDB/AARCH64/DarwinBoot.efi"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


assert sha256(SOURCE_PAYLOAD) == "c19ad7011aff78be5427911b1e0c0b36684ee5e63c3fb271d4731a715935ab49"
assert sha256(UNIXNU) == "620948b0a01c82465121e33e0183532a4439a3a97ec3394bb9753c4d5137494d"
assert sha256(DARWINBOOT) == "a3c32dead8e6d1d53e9ea767728e004bf6b20d6886672169c4c316d47ece257a"
assert not OUTPUT.exists(), f"refusing to overwrite {OUTPUT}"

shutil.copyfile(SOURCE_PAYLOAD, OUTPUT)
subprocess.run(
    ["mcopy", "-o", "-i", str(OUTPUT), str(UNIXNU), "::/EFI/UniXNU/UNIXNU.EFI"],
    check=True,
)
subprocess.run(
    ["mcopy", "-o", "-i", str(OUTPUT), str(DARWINBOOT), "::/EFI/UniXNU/DarwinBoot.efi"],
    check=True,
)
subprocess.run(
    ["/usr/bin/python3.11", str(TASK / ".scratch/verify-r30.py"), str(OUTPUT)],
    check=True,
)

"""Read back and verify every boot-critical item in the fresh r30 FAT image."""

import hashlib
import json
import struct
import subprocess
import sys
import tomllib
from pathlib import Path


IMAGE = Path(sys.argv[1])
BUILD = Path(
    "/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/"
    "mrr-w29/ipados-17.7.11-21H461/mrr_w29"
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def image_digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def read(name: str) -> bytes:
    return subprocess.check_output(["mtype", "-i", str(IMAGE), "::/EFI/UniXNU/" + name])


def parse_adt(data: bytes) -> dict[str, bytes]:
    result: dict[str, bytes] = {}

    def node(offset: int, parent: str) -> int:
        property_count, child_count = struct.unpack_from("<II", data, offset)
        offset += 8
        properties: dict[str, bytes] = {}
        for _ in range(property_count):
            key = data[offset : offset + 32].rstrip(b"\0").decode()
            size = struct.unpack_from("<I", data, offset + 32)[0] & 0x7FFFFFFF
            offset += 36
            properties[key] = data[offset : offset + size]
            offset += (size + 3) & ~3
        name = properties.get("name", b"").rstrip(b"\0").decode().strip("/")
        path = parent.rstrip("/") + "/" + name
        result.update({path + ":" + key: value for key, value in properties.items()})
        for _ in range(child_count):
            offset = node(offset, path)
        return offset

    assert node(0, "") == len(data)
    return result


expected = {
    "Payloads/kernel.macho": "a4a38df8b7a5bdb26df4cc446a01a60fd11135e31f04c4ebf6c228b43db55350",
    "Payloads/kernel.macho.adt": "870dd37c6f5643f1e7fef8b67eb3f94e079d63a8eda086f20f3d97789e322ad0",
    "Payloads/kernel.macho.trustcache": "7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7",
    "Payloads/scratch-data.img": "16975fb5fc39b2d99922d0a426ca219708c2b8c4a709f5bd26eac6e30a0bf946",
    "UNIXNU.EFI": "620948b0a01c82465121e33e0183532a4439a3a97ec3394bb9753c4d5137494d",
    "DarwinBoot.efi": "a3c32dead8e6d1d53e9ea767728e004bf6b20d6886672169c4c316d47ece257a",
}
files = {name: digest(read(name)) for name in expected}
assert files == expected, (files, expected)

configuration = tomllib.loads(read("unixnu.toml").decode())
entry = configuration["entry"][0]
arguments = entry["args"].split()
for required in (
    "pipa-gpu=3",
    "pipa-gpu-perf=7",
    "sheng-build-tag=mrr-r30-a650-mode3",
    "mrr-touch=1",
    "native-ufs-root=1",
    "sheng-pmgr=2",
):
    assert arguments.count(required) == 1, required
assert len(entry["args"].encode()) < 1000
assert entry["title"] == "mrr-w29 r30: A650 mode-3 and PMIC keys"

kernel = read("Payloads/kernel.macho")
for marker in (
    b"NativeAdreno",
    b"MRR-W29 Goodix GT7382",
    b"NativeHidInput",
):
    assert marker in kernel, marker
assert b"ShengHidInput" not in kernel

display_report = json.loads(
    (BUILD / "tree/build/native-legacy-display/build-report.json").read_text()
)
source_hashes = display_report["source_sha256"]
assert source_hashes["kits/mrr_w29/NativeHidInput.cpp"] == (
    "47d05081c3875286eb093a517c236f09730e37285de85b7f7f7d5399bc879c8a"
)
assert not any("ShengHidInput" in name for name in source_hashes)

unixnu = read("UNIXNU.EFI")
for menu_text in (
    "UEFI %u active    injected %u loaded / %u failed    kits %u    acpi %u",
    "Volume keys: choose     Power key: confirm",
):
    assert menu_text.encode("utf-16le") in unixnu, menu_text

seed = read("Payloads/scratch-data.img")
assert seed[:8] == b"DBRDISK1"
assert struct.unpack_from("<Q", seed, 16)[0] == 8 << 30

adt = parse_adt(read("Payloads/kernel.macho.adt"))


def adt_property(name: str) -> bytes:
    matches = [value for key, value in adt.items() if key.endswith(":" + name)]
    assert len(matches) == 1, (name, [key for key in adt if key.endswith(":" + name)])
    return matches[0]


unique_chip_id = struct.unpack("<Q", adt_property("unique-chip-id"))[0]
chip_id = struct.unpack("<I", adt_property("chip-id"))[0]
assert unique_chip_id == 0x77441C65B8F4767B
assert chip_id == 0x207
ramdisk = adt_property("PackedRAMDisk")
trust_cache = adt_property("TrustCache")
assert len(ramdisk) == 16 and ramdisk == bytes(16)
assert len(trust_cache) == 16 and trust_cache == bytes(16)

listing = subprocess.check_output(
    ["mdir", "-b", "-s", "-i", str(IMAGE), "::/EFI/UniXNU"], text=True
)
required_paths = {
    "::/EFI/UniXNU/unixnu.toml",
    "::/EFI/UniXNU/UNIXNU.EFI",
    "::/EFI/UniXNU/DarwinBoot.efi",
    "::/EFI/UniXNU/Payloads/kernel.macho",
    "::/EFI/UniXNU/Payloads/kernel.macho.adt",
    "::/EFI/UniXNU/Payloads/kernel.macho.trustcache",
    "::/EFI/UniXNU/Payloads/scratch-data.img",
}
assert required_paths.issubset(set(listing.splitlines())), listing
assert subprocess.run(
    ["mdir", "-i", str(IMAGE), "::/EFI/Boot"], capture_output=True
).returncode != 0
assert IMAGE.stat().st_size == 208 * 1024 * 1024

report = {
    "image": str(IMAGE),
    "sha256": image_digest(IMAGE),
    "bytes": IMAGE.stat().st_size,
    "args_bytes": len(entry["args"].encode()),
    "unique_chip_id": f"0x{unique_chip_id:016x}",
    "chip_id": f"0x{chip_id:x}",
    "files": files,
    "hardware_execution": False,
    "old_cache_used": False,
}
Path(str(IMAGE) + ".verified.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
print("PASS: fresh r30 A650 payload, EFI launchers, identity, trust cache, and Data seed")

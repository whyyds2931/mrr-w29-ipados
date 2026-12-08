#!/usr/bin/env python3
"""Compile the VerifiedRoot provider and two signed policies for the XNU link.

From unixnu-sm-t733 (4c679b4) scripts/build-root-policy-archive.py. gts7xlwifi changes: the policies are the
owner policies the earlier S7plus-iPadOS route generated for the same SHNGROOT image on sda39 (OS 04769D26,
SystemOS 8846FE78, VROOT01, one RSA-3072 anchor), copied to .cache/firmware/root-policies; the archive is named
libVerifiedRootProbe.a for CONFIG_XNU_VERIFIED_ROOT_ARCHIVE; no iPhoneOS SDK is needed for the policy object.
"""

import argparse
import json
from pathlib import Path
import struct
import subprocess


def compile_c(record, source, destination, include, log):
    command = []
    arguments = record["arguments"]
    index = 0
    while index < len(arguments):
        value = arguments[index]
        if value == record["file"]:
            command.append(str(source))
        elif value == "-o":
            command.extend(["-o", str(destination)])
            index += 1
        elif value in ("-MF", "-MJ"):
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
                    "-Wno-unsafe-buffer-usage", "-Wno-shadow-header"])
    log.with_suffix(".command.json").write_text(json.dumps(command, indent=2) + "\n")
    with log.open("w") as stream:
        subprocess.run(command, cwd=record["directory"], stdout=stream,
                       stderr=subprocess.STDOUT, check=True)


def assembler_path(path):
    return str(path).replace("\\", "\\\\").replace('"', '\\"')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree", type=Path, required=True)
    parser.add_argument("--policies", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    tree = args.tree.resolve()
    policies = args.policies.resolve()
    output = args.output.resolve()
    recipe = tree / "build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/bsd/DEVELOPMENT/bsd_init.o.json"
    record = json.loads(recipe.read_text().strip().rstrip(","))
    kit = tree / "kits/VerifiedRoot"
    anchor = policies / "os/trusted-key.bin"
    key = anchor.read_bytes()
    if len(key) != 395 or key != (policies / "systemos/trusted-key.bin").read_bytes():
        raise ValueError("Both policies must use the same complete public anchor")

    manifests = []
    for component in ("os", "systemos"):
        path = policies / component / "manifest.bin"
        with path.open("rb") as stream:
            header = stream.read(160)

        size = path.stat().st_size
        if len(header) != 160 or header[:8] != b"VROOT01\0":
            raise ValueError("Missing signed policy header: " + component)

        image_bytes, block_count = struct.unpack_from("<QQ", header, 24)
        if size != 544 + block_count * 32:
            raise ValueError("Incomplete signed policy: " + component)

        manifests.append({"component": component, "path": path, "bytes": size,
                          "image_bytes": image_bytes, "block_count": block_count})

    output.mkdir(parents=True, exist_ok=True)

    def compile_assembly(name, lines):
        source = output / (name + ".S")
        destination = output / (name + ".o")
        source.write_text("\n".join(lines) + "\n")
        with (output / (name + ".log")).open("w") as stream:
            subprocess.run([
                "clang", "-target", "arm64-apple-ios17.0",
                "-c", str(source), "-o", str(destination),
            ], stdout=stream, stderr=subprocess.STDOUT, check=True)
        return destination

    # Keep every Mach-O input below 64 MiB. ld64-956.6 on Linux crashes in its
    # parallel input parser when the two manifests are emitted as one ~70 MiB
    # __const section. The exported symbols and byte-for-byte policy payloads
    # stay identical; the table carries ordinary relocations to split objects.
    policy_objects = [compile_assembly("policy-key", [
        ".section __DATA_CONST,__const", ".balign 8",
        ".globl _verified_root_key", "_verified_root_key:",
        '.incbin "' + assembler_path(anchor) + '"',
    ])]
    for item in manifests:
        symbol = "_verified_root_" + item["component"] + "_manifest"
        policy_objects.append(compile_assembly("policy-" + item["component"], [
            ".section __DATA_CONST,__vroot_" + ("os" if item["component"] == "os" else "sys"),
            ".balign 8",
            ".globl " + symbol, symbol + ":",
            '.incbin "' + assembler_path(item["path"]) + '"',
        ]))

    table = [
        ".section __DATA_CONST,__const", ".balign 8",
        ".globl _verified_root_policies", "_verified_root_policies:",
    ]
    for item in manifests:
        table.append(".quad _verified_root_" + item["component"] + "_manifest, " + str(item["bytes"]))
    table.extend([
        ".globl _verified_root_policy_count", "_verified_root_policy_count:", ".quad 2",
    ])
    policy_objects.append(compile_assembly("policy-table", table))

    objects = []
    for relative in ("src/verified_root.c", "adapters/xnu_crypto.c"):
        source = kit / relative
        destination = output / (source.stem + ".o")
        compile_c(record, source, destination, kit / "include", output / (source.stem + ".log"))
        objects.append(destination)

    objects.extend(policy_objects)

    archive = output / "libVerifiedRootProbe.a"
    archive.unlink(missing_ok=True)
    subprocess.run(["xcrun", "ar", "rcs", str(archive), *map(str, objects)], check=True)
    report = {
        "compile_recipe": str(recipe),
        "public_anchor": str(anchor),
        "archive": str(archive),
        "archive_bytes": archive.stat().st_size,
        "policy_objects": [str(path) for path in policy_objects],
        "policies": [{**item, "path": str(item["path"])} for item in manifests],
        "exports": ["vr_open", "vr_verify_block", "vr_xnu_crypto", "verified_root_key",
                    "verified_root_policies", "verified_root_policy_count",
                    "verified_root_os_manifest", "verified_root_systemos_manifest"],
    }
    (output / "inputs.json").write_text(json.dumps(report, indent=2) + "\n")
    print(archive)


if __name__ == "__main__":
    main()

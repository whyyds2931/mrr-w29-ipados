#!/usr/bin/env python3
"""Build the owner-signed Adreno userspace pieces for ARM64/iOS 17: the Metal plugin bundle (drivers/AdrenoMetal/NativeAdrenoMetalPlugin.mm)
and the launchd probe daemon with its job plist (NativeAdrenoProbeDaemon.cpp).

Output (ignored, never committed): build/adreno-metal-plugin/NativeAdrenoMetal.bundle with a 4 KiB-page ad-hoc signature, and
trust.json with its CDHash. The bundle is staged into the Data seed by add-gpu-plugin-data.py and trusted through an extra
owner trust module (make-owner-trust-bundle.py); neither changes the original trust modules, AMFI or any Apple signature."""
import argparse
import hashlib
import json
import math
import os
import plistlib
import re
import shlex
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# --target ios27: the arm64e build for iPadOS 27 (24A446), whose render server is an arm64e process.
# --target macos27: the arm64e build for macOS 27 (26C5035r), in the macOS bundle layout (Contents/MacOS).
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--target', choices=('ios', 'ios27', 'macos27'), default='ios')
parser.add_argument('--no-replay', action='store_true', help='omit the optional host simulation capture used by diagnostic probes')
parser.add_argument('--translator-source', type=Path, help='use an existing pinned and patched translator checkout')
parser.add_argument('--reuse-bridge', action='store_true', help='reuse the matching Rust archive for a frontend relink')
parser.add_argument('--check-runtime-draws', action='store_true', help='enable runtime draw-state comparison diagnostics')
args = parser.parse_args()
MACOS = args.target == 'macos27'
# IOS27 marks the arm64e builds (iPadOS 27 and macOS 27): pointer authentication, the PAC bridge and the arm64e checks.
IOS27 = args.target in ('ios27', 'macos27')
OUT = ROOT / 'build' / {'ios': 'adreno-metal-plugin', 'ios27': 'adreno-metal-plugin27', 'macos27': 'adreno-metal-plugin-macos27'}[args.target]
bundle = OUT / 'NativeAdrenoMetal.bundle'
# macOS bundles keep the executable in Contents/MacOS; Turnip stays beside it (turnip::libraryPath).
contents = bundle / 'Contents' if MACOS else bundle
code_dir = contents / 'MacOS' if MACOS else bundle
# Data files of a macOS bundle are sealed only under Contents/Resources; codesign treats other files in Contents as code.
resources = contents / 'Resources' if MACOS else bundle
if OUT.exists():
    shutil.rmtree(OUT)
code_dir.mkdir(parents=True)
resources.mkdir(parents=True, exist_ok=True)
sdk = os.environ.get('UNIXNU_SDKROOT')
if not sdk:
    sdk = subprocess.check_output(['xcrun', '--sdk', 'macosx' if MACOS else 'iphoneos', '--show-sdk-path'], text=True).strip()
cc = os.environ.get('CROSS_CLANG') or shutil.which('clang')
if not cc:
    raise SystemExit('Set CROSS_CLANG to the Darwin cross clang executable')
cxx = os.environ.get('CROSS_CLANGXX')
if not cxx:
    sibling = Path(cc).with_name('clang++')
    cxx = str(sibling) if sibling.is_file() else shutil.which('clang++')
if not cxx:
    raise SystemExit('Set CROSS_CLANGXX to the Darwin cross clang++ executable')
link_flags = shlex.split(os.environ.get('CROSS_EXTRA_FLAGS', ''))
# Clang 24 diagnoses an absolute -fuse-ld= path as deprecated, and this build
# intentionally promotes warnings to errors. Keep accepting the shared build
# environment while passing the current spelling to the driver.
link_flags = [('--ld-path=' + flag.removeprefix('-fuse-ld=')) if flag.startswith('-fuse-ld=/') else flag
              for flag in link_flags]
base = [cc, '-target', {'ios': 'arm64-apple-ios17.0', 'ios27': 'arm64e-apple-ios27.0', 'macos27': 'arm64e-apple-macos27.0'}[args.target], '-isysroot', sdk, '-O2', '-g', '-Wall', '-Wextra', '-Werror',
        '-fstack-protector-strong']


def configured_tool(env_name, candidates):
    configured = os.environ.get(env_name)
    if configured:
        path = Path(configured)
        if not path.is_file():
            raise SystemExit(f'{env_name} does not name a file: {path}')
        return str(path)
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise SystemExit(f'Set {env_name}; no usable candidate was found')


DWARFDUMP = configured_tool('UNIXNU_DWARFDUMP', ['/usr/lib/llvm-21/bin/llvm-dwarfdump', shutil.which('llvm-dwarfdump')])
STRIP = configured_tool('UNIXNU_STRIP', ['/opt/unixnu-linux/CommandLineTools/usr/bin/strip', shutil.which('strip')])
RCODESIGN = configured_tool('UNIXNU_RCODESIGN', ['/home/whyyds/ipados-research/metal-r34/bin/rcodesign', shutil.which('rcodesign')])


def macho_signature(path):
    """Validate an ad-hoc thin Mach-O signature and return its trust-cache CDHash."""
    data = Path(path).read_bytes()
    if len(data) < 32 or struct.unpack_from('<I', data)[0] != 0xfeedfacf:
        raise SystemExit(f'expected a thin 64-bit little-endian Mach-O: {path}')
    ncmds, sizeofcmds = struct.unpack_from('<II', data, 16)
    cursor, command_end, signature_range = 32, 32 + sizeofcmds, None
    if command_end > len(data):
        raise SystemExit(f'truncated Mach-O load commands: {path}')
    for _ in range(ncmds):
        if cursor + 8 > command_end:
            raise SystemExit(f'truncated Mach-O load command: {path}')
        command, command_size = struct.unpack_from('<II', data, cursor)
        if command_size < 8 or cursor + command_size > command_end:
            raise SystemExit(f'invalid Mach-O load command size: {path}')
        if command == 0x1d:
            if command_size < 16 or signature_range is not None:
                raise SystemExit(f'invalid LC_CODE_SIGNATURE: {path}')
            signature_range = struct.unpack_from('<II', data, cursor + 8)
        cursor += command_size
    if signature_range is None:
        raise SystemExit(f'no LC_CODE_SIGNATURE: {path}')
    signature_offset, signature_size = signature_range
    signature_end = signature_offset + signature_size
    if signature_end > len(data) or signature_size < 12:
        raise SystemExit(f'code signature range is outside the file: {path}')
    magic, superblob_length, blob_count = struct.unpack_from('>III', data, signature_offset)
    if magic != 0xfade0cc0 or not 12 + blob_count * 8 <= superblob_length <= signature_size:
        raise SystemExit(f'invalid embedded signature SuperBlob: {path}')
    blobs = {}
    for index in range(blob_count):
        slot, relative = struct.unpack_from('>II', data, signature_offset + 12 + index * 8)
        blob_start = signature_offset + relative
        if blob_start + 8 > signature_offset + superblob_length:
            raise SystemExit(f'embedded signature blob is outside the SuperBlob: {path}')
        blob_magic, blob_length = struct.unpack_from('>II', data, blob_start)
        if blob_length < 8 or blob_start + blob_length > signature_offset + superblob_length:
            raise SystemExit(f'invalid embedded signature blob length: {path}')
        blobs[slot] = (blob_start, blob_length, blob_magic)
    if 0 not in blobs:
        raise SystemExit(f'embedded signature has no CodeDirectory: {path}')
    cd_start, cd_length, cd_magic = blobs[0]
    if cd_magic != 0xfade0c02 or cd_length < 44:
        raise SystemExit(f'invalid CodeDirectory: {path}')
    cd = data[cd_start:cd_start + cd_length]
    flags, hash_offset, identifier_offset, special_slots, code_slots, code_limit = struct.unpack_from('>6I', cd, 12)
    hash_size, hash_type, platform, page_exponent = struct.unpack_from('>4B', cd, 36)
    if not flags & 0x2:
        raise SystemExit(f'CodeDirectory is not ad-hoc: {path}')
    page_size = 1 << page_exponent
    if page_size != 4096:
        raise SystemExit(f'CodeDirectory page size is {page_size}, expected 4096: {path}')
    algorithms = {1: ('sha1', hashlib.sha1), 2: ('sha256', hashlib.sha256),
                  3: ('sha256-truncated', hashlib.sha256), 4: ('sha384', hashlib.sha384)}
    if hash_type not in algorithms:
        raise SystemExit(f'unsupported CodeDirectory hash type {hash_type}: {path}')
    digest_name, digest = algorithms[hash_type]
    if hash_size > digest().digest_size or hash_offset + code_slots * hash_size > cd_length:
        raise SystemExit(f'invalid CodeDirectory hash table: {path}')
    if code_limit != signature_offset or code_slots != math.ceil(code_limit / page_size):
        raise SystemExit(f'CodeDirectory code range does not cover the Mach-O prefix exactly: {path}')
    for slot in range(code_slots):
        start = slot * page_size
        expected = cd[hash_offset + slot * hash_size:hash_offset + (slot + 1) * hash_size]
        actual = digest(data[start:min(start + page_size, code_limit)]).digest()[:hash_size]
        if expected != actual:
            raise SystemExit(f'CodeDirectory page digest {slot} does not match: {path}')
    identifier_end = cd.find(b'\0', identifier_offset)
    if not 0 <= identifier_offset < identifier_end <= cd_length:
        raise SystemExit(f'invalid CodeDirectory identifier: {path}')
    identifier = cd[identifier_offset:identifier_end].decode('utf-8')
    entitlements = None
    if 5 in blobs:
        entitlement_start, entitlement_length, entitlement_magic = blobs[5]
        if entitlement_magic != 0xfade7171:
            raise SystemExit(f'invalid XML entitlement blob: {path}')
        entitlement_blob = data[entitlement_start:entitlement_start + entitlement_length]
        entitlements = plistlib.loads(entitlement_blob[8:])
        if special_slots < 5 or hash_offset < 5 * hash_size:
            raise SystemExit(f'CodeDirectory does not cover its entitlement blob: {path}')
        expected = cd[hash_offset - 5 * hash_size:hash_offset - 4 * hash_size]
        if expected != digest(entitlement_blob).digest()[:hash_size]:
            raise SystemExit(f'CodeDirectory entitlement digest does not match: {path}')
    cd_digest = digest(cd).digest()
    # Apple's CDHash is the selected CodeDirectory digest truncated to 20 bytes.
    cdhash = cd_digest[:20].hex()
    info = subprocess.check_output([RCODESIGN, 'print-signature-info', str(path)], text=True, stderr=subprocess.STDOUT)
    if 'flags: CodeSignatureFlags(ADHOC)' not in info or f'identifier: {identifier}' not in info:
        raise SystemExit(f'rcodesign signature report disagrees with the parsed CodeDirectory: {path}')
    if f'{digest_name.split("-")[0]}: {cd_digest.hex()}' not in info and digest_name != 'sha256-truncated':
        raise SystemExit(f'rcodesign digest report disagrees with the parsed CodeDirectory: {path}')
    return {'cdhash': cdhash, 'identifier': identifier, 'page_size': page_size,
            'hash_type': hash_type, 'hash_name': digest_name, 'platform': platform,
            'code_slots': code_slots, 'entitlements': entitlements}


def adhoc_sign(path, identifier=None, entitlements=None):
    command = [RCODESIGN, 'sign']
    if identifier:
        command += ['--binary-identifier', identifier]
    if entitlements:
        command += ['--entitlements-xml-file', str(entitlements)]
    command.append(str(path))
    subprocess.run(command, check=True)
    return macho_signature(path if Path(path).is_file() else code_dir / 'NativeAdrenoMetal')
source_hash = hashlib.sha256()
for path in sorted((ROOT / 'drivers/AdrenoMetal').rglob('*')):
    if path.is_file() and '.git' not in path.parts and path.relative_to(ROOT / 'drivers/AdrenoMetal').parts[0] != 'tools' and path.suffix in ('.h','.mm','.cpp','.rs','.patch'):
        source_hash.update(str(path.relative_to(ROOT / 'drivers/AdrenoMetal')).encode())
        source_hash.update(path.read_bytes())
metal_build_id = source_hash.hexdigest()
base += ['-DNATIVE_METAL_BUILD_ID="' + metal_build_id + '"']
(resources / 'gpu-build.json').write_text(json.dumps({'metal_source_sha256': metal_build_id, 'target': args.target}, indent=2)+'\n')
VULKAN_INCLUDE = ROOT / '.cache/mesa-work/include'
TURNIP = ROOT / 'build' / ('mesa-tu-' + args.target) / 'src/freedreno/vulkan/libvulkan_freedreno.dylib'
turnip_profile = TURNIP.parents[3] / 'builtin-build-profile.json'
if turnip_profile.is_file():
    manifest = json.loads((resources / 'gpu-build.json').read_text())
    manifest['turnip'] = json.loads(turnip_profile.read_text())
    (resources / 'gpu-build.json').write_text(json.dumps(manifest, indent=2)+'\n')
if not TURNIP.is_file():
    raise SystemExit('Build Turnip first: python3 scripts/build-turnip-darwin.py --target ' + args.target)
subprocess.run([sys.executable, ROOT / 'scripts/gen-turnip-smoke-shaders.py'], check=True)
# Turnip's first submission, recorded on the host, for the plugin's prefix replay (build/turnip-smoke/TurnipReplay.h).
if args.no_replay:
    (ROOT / 'build/turnip-smoke/TurnipReplay.h').unlink(missing_ok=True)
else:
    subprocess.run([sys.executable, ROOT / 'scripts/gen-turnip-replay.py'], check=True)
BRIDGE_TARGET = args.target
bridge_command = [sys.executable, ROOT / 'scripts/build-adreno-metal-bridge.py', '--target', BRIDGE_TARGET]
if args.translator_source:
    bridge_command += ['--source', args.translator_source]
if args.check_runtime_draws:
    bridge_command += ['--check-runtime-draws']
if args.reuse_bridge:
    bridge_command += ['--reuse-current']
subprocess.run([str(value) for value in bridge_command], check=True)
BRIDGE = ROOT / 'build/adreno-metal-bridge' / BRIDGE_TARGET / 'libadreno_metal_bridge.a'
manifest = json.loads((resources / 'gpu-build.json').read_text())
manifest['component'] = subprocess.check_output(['git', '-C', str(ROOT / 'drivers/AdrenoMetal'), 'rev-parse', 'HEAD'], text=True).strip()
runtime_source = ROOT / '.cache/gpu-reference/metal2vulkan'
runtime_pin = subprocess.check_output(['git', '-C', str(runtime_source), 'rev-parse', 'HEAD'], text=True).strip()
index_env = dict(os.environ, GIT_INDEX_FILE=str(ROOT / 'build/r42-runtime-identity.index'))
subprocess.run(['git','-C',str(runtime_source),'read-tree','HEAD'],env=index_env,check=True)
subprocess.run(['git','-C',str(runtime_source),'add','-A'],env=index_env,check=True)
runtime_tree = subprocess.check_output(['git','-C',str(runtime_source),'write-tree'],env=index_env,text=True).strip()
Path(index_env['GIT_INDEX_FILE']).unlink()
bridge_identity = {'component': runtime_pin, 'runtime': hashlib.sha256((runtime_pin+'\n'+runtime_tree).encode()).hexdigest()[:32]}
manifest['reference_runtime_tree'] = runtime_tree
manifest['bridge_component'] = bridge_identity['component']
manifest['runtime_draw_checks'] = args.check_runtime_draws
uuid_text = subprocess.check_output([DWARFDUMP, '--uuid', str(TURNIP)], text=True)
turnip_uuid = re.search(r'UUID:\s+([0-9a-fA-F-]{36})', uuid_text)
if not turnip_uuid:
    raise SystemExit('Turnip must provide a Mach-O UUID for the shader cache identity')
manifest['runtime'] = bridge_identity['runtime']
manifest['turnip_uuid'] = turnip_uuid[1].replace('-', '').lower()
manifest['cache_build'] = manifest['runtime'] + '-' + manifest['turnip_uuid']
(resources / 'gpu-build.json').write_text(json.dumps(manifest, indent=2)+'\n')
# arm64e: the Rust objects' imports that take a callback go through the signing wrappers of RustPacBoundary.c, and their indirect branches
# are routed through its stripping trampolines after the link (scripts/rust-pac-rewrite.py).
link_extra, PAC_RENAMES = [], {'_pthread_create': '_nmb_pac_pthread_create', '__tlv_atexit': '_nmb_pac_tlv_atexit',
                               '_atexit': '_nmb_pac_atexit', '___cxa_atexit': '_nmb_pac_cxa_atexit',
                               '__dyld_register_func_for_add_image': '_nmb_pac_dyld_register_func_for_add_image',
                               '__Unwind_Backtrace': '_nmb_pac_Unwind_Backtrace', '_dlsym': '_nmb_pac_dlsym'}
if IOS27:
    objcopy = next(p for p in ['/opt/homebrew/opt/llvm/bin/llvm-objcopy', shutil.which('llvm-objcopy') or ''] if p and Path(p).exists())
    pac_bridge = OUT / 'libadreno_metal_bridge_pac.a'
    subprocess.run([objcopy, *[f'--redefine-sym={a}={b}' for a, b in PAC_RENAMES.items()], BRIDGE, pac_bridge], check=True)
    BRIDGE = pac_bridge
    boundary = OUT / 'RustPacBoundary.o'
    subprocess.run([*base, '-std=c11', '-I', VULKAN_INCLUDE, '-c', ROOT / 'drivers/AdrenoMetal/bridge/RustPacBoundary.c', '-o', boundary],
                   check=True)
    link_extra = [boundary, '-Wl,-map,' + str(OUT / 'NativeAdrenoMetal.map')]
subprocess.run([sys.executable, ROOT / 'scripts/gen-scanout-opaque4.py'], check=True)
pm4 = OUT / 'AdrenoPM4.o'
subprocess.run([*base, '-std=c11', '-c', ROOT / 'kits/AdrenoPM4/AdrenoPM4.c', '-o', pm4], check=True)
exe = code_dir / 'NativeAdrenoMetal'
# The OS image's .metallib paths (build/prime-list.txt, one per line), carried in the executable's __DATA,__primelist section as well: the
# render server's sandbox may refuse to read the list file beside the bundle, and the plugin then primes from this copy (PrimeShaders.h).
PRIME_LIST = ROOT / 'build/prime-list.txt'
prime_section = [f'-Wl,-sectcreate,__DATA,__primelist,{PRIME_LIST}'] if PRIME_LIST.is_file() and not MACOS else []
subprocess.run([cxx, *base[1:], '-std=c++17', '-fobjc-arc', '-Wno-deprecated-declarations', '-Wno-unused-but-set-variable', '-bundle',
                '-I', ROOT / 'drivers/Adreno740', '-I', ROOT / 'kits/AdrenoPM4', '-I', VULKAN_INCLUDE, '-I', ROOT / 'build/turnip-smoke',
                '-x', 'objective-c++', ROOT / 'drivers/AdrenoMetal/NativeAdrenoMetalPlugin.mm',
                ROOT / 'drivers/AdrenoMetal/NativeBridgeMetalFrontend.mm', '-x', 'none', pm4, BRIDGE,
                *link_extra, '-Wl,-dead_strip', *prime_section, '-lobjc', '-framework', 'Foundation', '-framework', 'Metal', '-framework', 'IOSurface',
                # macOS: the device class subclasses IOGPU's IOGPUMetalDevice (the SDK's private IOGPU.tbd exports it) and the
                # IOGPU adapter (IOGPUMetalDeviceShim.h) keeps the accelerator port with IOKit.
                *(['-F', f'{sdk}/System/Library/PrivateFrameworks', '-framework', 'IOGPU', '-framework', 'IOKit'] if MACOS else []),
                *link_flags, '-o', exe],
               check=True)
if IOS27:
    subprocess.run([sys.executable, ROOT / 'scripts/rust-pac-rewrite.py', exe, OUT / 'NativeAdrenoMetal.map', 'libadreno_metal_bridge_pac.a'],
                   check=True)
subprocess.run([STRIP, '-x', exe], check=True)
# The linker writes the debug symbols of the Rust bridge next to the executable; keep them beside the bundle, not in the image.
symbols = OUT / 'NativeAdrenoMetal.dSYM'
shutil.rmtree(symbols, ignore_errors=True)
if (code_dir / 'NativeAdrenoMetal.dSYM').exists():
    shutil.move(code_dir / 'NativeAdrenoMetal.dSYM', symbols)
# Turnip (the real Mesa Vulkan driver with the native Darwin kernel backend) travels inside the plugin bundle, signed on its own with 4 KiB pages so its
# CDHash can be trusted like the plugin's. It is signed before the bundle so the bundle's resource seal covers the final bytes.
turnip_lib = code_dir / 'libvulkan_freedreno.dylib'
shutil.copyfile(TURNIP, turnip_lib)
subprocess.run([STRIP, '-x', turnip_lib], check=True)
# Mesa's entry point tables name every Vulkan entry point through weak declarations; the ones Turnip leaves out are weak imports
# looked up in the flat namespace, which dyld searches every loaded image for in each process that opens a device. Bound to the
# library itself they stay NULL without the search.
subprocess.run([sys.executable, ROOT / 'scripts/macho-self-bind-weak-imports.py', turnip_lib], check=True)
turnip_signature = adhoc_sign(turnip_lib, 'org.blu-sharky.turnip')
(contents / 'Info.plist').write_bytes(plistlib.dumps(dict(
    CFBundleIdentifier='org.blu-sharky.NativeAdrenoMetal', CFBundleExecutable='NativeAdrenoMetal', CFBundlePackageType='BNDL',
    CFBundleVersion='1', CFBundleShortVersionString='1', NSPrincipalClass='NativeAdrenoMetalDevice',
    **({'LSMinimumSystemVersion': '27.0'} if MACOS else {'MinimumOSVersion': '27.0' if IOS27 else '17.0'})), fmt=plistlib.FMT_XML))
plugin_signature = adhoc_sign(bundle)
# rcodesign recursively signs Mach-O files in a bundle. Re-read Turnip after the
# resource seal is complete so the trust cache always records the final bytes.
turnip_signature = macho_signature(turnip_lib)
cdhash = plugin_signature['cdhash']
turnip_cdhash = turnip_signature['cdhash']
header = exe.read_bytes()[:16]
magic, cputype, subtype = int.from_bytes(header[0:4], 'little'), int.from_bytes(header[4:8], 'little'), int.from_bytes(header[8:12], 'little')
assert (magic, cputype, subtype & 0xffffff) == (0xfeedfacf, 0x100000c, 2 if IOS27 else 0), 'expected an arm64e (27) or ARM64 (17) Mach-O'
# The probe daemon (launchd starts it as an owner job). The original platform sandbox policy refuses IOServiceOpen for any user-client class
# a process has not been granted (the same refusal an unentitled consumer got in the offline owner tests), so it carries exactly the grant that
# worked there: com.apple.security.iokit-user-client-class naming the one class it opens, plus no-container.
entitlements = OUT / 'adrenoprobed-entitlements.plist'
# The logging grants let it read the whole unified log for the export (NativeOsLogExport.mm).
entitlements.write_bytes(plistlib.dumps({'com.apple.private.security.no-container': True,
                                         'com.apple.security.iokit-user-client-class': ['AGXDeviceUserClient'],
                                         'com.apple.private.logging.admin': True, 'com.apple.private.logging.diagnostic': True,
                                         'com.apple.private.logging.stream': True}))
daemon = OUT / 'adrenoprobed'
subprocess.run([cxx, *base[1:], '-std=c++17', '-I', ROOT / 'drivers/Adreno740', '-I', ROOT / 'kits/AdrenoPM4', '-I', VULKAN_INCLUDE,
                '-I', ROOT / 'build/turnip-smoke',
                ROOT / 'drivers/AdrenoMetal/NativeAdrenoProbeDaemon.cpp', '-x', 'objective-c++', '-fobjc-arc',
                ROOT / 'drivers/AdrenoMetal/NativeOsLogExport.mm', '-x', 'none', pm4, '-framework', 'Foundation', '-lz',
                *link_flags, '-o', daemon], check=True)
daemon_signature = adhoc_sign(daemon, 'org.blu-sharky.adrenoprobed', entitlements)
actual = daemon_signature['entitlements']
assert actual == plistlib.loads(entitlements.read_bytes()), 'the signed entitlement set differs'
daemon_cdhash = daemon_signature['cdhash']
(OUT / 'org.blu-sharky.adrenoprobed.plist').write_bytes(plistlib.dumps(dict(
    Label='org.blu-sharky.adrenoprobed', ProgramArguments=['/private/var/ngpu/bin/adrenoprobed'], RunAtLoad=True,
    KeepAlive=False, ThrottleInterval=30, UserName='root', StandardErrorPath='/dev/null'), fmt=plistlib.FMT_XML))
# launchd may enumerate the directory without our overlay's new names, so the same job is also offered under the name of an existing,
# non-essential RunAtLoad job (the display FDR loader: root, no MachServices): the overlay answers a lookup of that name first.
(OUT / 'com.apple.iomfb_fdr_loader.plist').write_bytes(plistlib.dumps(dict(
    Label='com.apple.iomfb_fdr_loader', ProgramArguments=['/private/var/ngpu/bin/adrenoprobed'], RunAtLoad=True,
    KeepAlive=False, LimitLoadToSessionType='System', ProcessType='Interactive', StandardErrorPath='/dev/null'), fmt=plistlib.FMT_XML))
# Bluetooth is unused on this board; its job is RunAtLoad and was seen to be exec'd on every boot (the exec observer lists bluetoothd).
(OUT / 'com.apple.bluetoothd.plist').write_bytes(plistlib.dumps(dict(
    Label='com.apple.bluetoothd', ProgramArguments=['/private/var/ngpu/bin/adrenoprobed'], RunAtLoad=True, KeepAlive=False,
    ProcessType='Interactive', StandardErrorPath='/dev/null'), fmt=plistlib.FMT_XML))
(OUT / 'trust.json').write_text(json.dumps(dict(cdhash=cdhash, daemon_cdhash=daemon_cdhash, turnip_cdhash=turnip_cdhash, bundle='NativeAdrenoMetal.bundle',
    executable_bytes=exe.stat().st_size, purpose='owner-built plugin and probe daemon; trusted only through an extra owner trust module'),
    indent=2) + '\n')
if MACOS:
    subprocess.run([sys.executable, ROOT / 'drivers/AdrenoMetal/tools/build-shader-cache-app.py', OUT], check=True)
print('PASS: Adreno plugin bundle and probe daemon built and 4K-signed, CDHashes', cdhash, daemon_cdhash, turnip_cdhash)

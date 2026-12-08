"""Read-only final FAT audit; no claim of hardware/Metal success."""
import argparse
import hashlib
import json
import plistlib
import struct
import subprocess
import tomllib
import zlib
from pathlib import Path

ROOT = Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
BUILD = ROOT / 'out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29'
parser = argparse.ArgumentParser()
parser.add_argument('--image', type=Path, default=Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-metal-r34-fixed.img'))
parser.add_argument('--record', type=Path, default=BUILD / 'payload/payload.json')
parser.add_argument('--report', type=Path, default=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch/r34-final-audit.json'))
parser.add_argument('--tag')
options = parser.parse_args()
IMAGE, REPORT = options.image, options.report
def sha(data):
    return hashlib.sha256(data).hexdigest()
def read(name):
    return subprocess.check_output(['mtype', '-i', str(IMAGE), '::/EFI/UNIXNU/' + name])
record = json.loads(options.record.read_text())
files = {}
expected = {
    'Payloads/kernel.macho': record['payload_kernel_sha256'],
    'Payloads/kernel.macho.adt': record['adt_sha256'],
    'Payloads/kernel.macho.trustcache': record['trust_cache_sha256'],
    'Payloads/kernel.macho.gpuaddon': record['gpu_addon_sha256'],
    'Payloads/scratch-data.img': record['data_ramdisk_sha256'],
    'UNIXNU.EFI': 'f270e93a801836a7b42f0ecec6af9dac2e9c9b884abdb5529e5d8b18ed998ee9',
    'DarwinBoot.efi': 'a3c32dead8e6d1d53e9ea767728e004bf6b20d6886672169c4c316d47ece257a',
    'MrrButtonsDxe.efi': '167f5808dd12060eca614e84458d33f0ddd1b63b11b517bf996e0cc8f304fb1f',
}
for name, digest in expected.items():
    data = read(name)
    assert sha(data) == digest, name
    files[name] = digest
    if name.endswith('.efi') or name.endswith('.EFI'):
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        assert data[:2] == b'MZ' and data[pe:pe+4] == b'PE\0\0'
        assert struct.unpack_from('<H', data, pe+4)[0] == 0xaa64
        assert struct.unpack_from('<H', data, pe+24+68)[0] == (10 if name == 'UNIXNU.EFI' else 11), name
    if name == 'DarwinBoot.efi':
        assert b'GpuAddon' in data and '.gpuaddon'.encode('utf-16le') in data
    if name.endswith('scratch-data.img'):
        assert data[:8] == b'DBRDISK1' and struct.unpack_from('<Q', data, 16)[0] == 8 << 30

config_bytes = read('unixnu.toml')
config = tomllib.loads(config_bytes.decode())
assert config['driver'] == [{'path': 'MrrButtonsDxe.efi', 'connect': False}]
assert config['boot']['timeout'] == 10 and config['boot']['default'] == 'xnu'
args = config['entry'][0]['args']
assert args == record['kernel_args'] and len(args.encode()) + 159 < 1000
if options.tag:
    assert 'sheng-build-tag=' + options.tag in args.split()
tokens = args.split()
keys = [token.split('=', 1)[0] for token in tokens]
assert len(keys) == len(set(keys)), 'duplicate boot arguments'
for token in ('pipa-gpu=12', 'pipa-gpu-perf=7', 'pipa-ddr-vote=0', 'gpu-addon=1', 'fb-gpu=1',
              'fb-wc=1', 'mrr-touch=1', 'mrr-bl=1', 'mrr-uefi-diag=1'):
    assert tokens.count(token) == 1, token
kernel = read('Payloads/kernel.macho')
for marker in (b'NativeAdreno', b'MRR-W29 Goodix GT7382', b'NativeHidInput', b'MRR GPU mode=', b'MRR UEFI active,loaded,failed='):
    assert marker in kernel, marker
assert b'ShengHidInput' not in kernel
if options.tag in ('mrr-r35-metal-handoff', 'mrr-r36-metal-coherent', 'mrr-r37-metal-byte8', 'mrr-r38-metal-byte32', 'mrr-r39-metal-bounds32', 'mrr-r40-metal-global32', 'mrr-r41-apriv-diag', 'mrr-r42-reference', 'mrr-r43-pace', 'mrr-r44-scanout'):
    for marker in (b'MRR GPU_ADDON', b'MRR GPU_HANDOFF', b'MRR METAL_DISCOVERY', b'MRR METAL_CLIENT'):
        assert marker in kernel, marker
    assert b'sheng-fb-gpu\0' not in kernel, 'obsolete display gate still linked'
if options.tag in ('mrr-r36-metal-coherent', 'mrr-r37-metal-byte8', 'mrr-r38-metal-byte32', 'mrr-r39-metal-bounds32', 'mrr-r40-metal-global32', 'mrr-r41-apriv-diag', 'mrr-r42-reference', 'mrr-r43-pace', 'mrr-r44-scanout'):
    for marker in (b'MRR GPU_COHERENT', b'MRR GPU_VM', b'cached coherent failed'):
        assert marker in kernel, marker

adt = read('Payloads/kernel.macho.adt')
props = {}
def node(at, parent):
    np, nc = struct.unpack_from('<II', adt, at)
    at += 8
    current = {}
    for _ in range(np):
        name = adt[at:at+32].rstrip(b'\0').decode()
        size = struct.unpack_from('<I', adt, at+32)[0] & 0x7fffffff
        at += 36
        current[name] = adt[at:at+size]
        at += (size+3) & ~3
    path = parent + '/' + current.get('name', b'').rstrip(b'\0').decode().strip('/')
    props.update({path + ':' + k: v for k, v in current.items()})
    for _ in range(nc):
        at = node(at, path)
    return at
assert node(0, '') == len(adt)
def prop(name):
    found = [v for k,v in props.items() if k.endswith(':' + name)]
    assert len(found) == 1, name
    return found[0]
assert struct.unpack('<Q', prop('unique-chip-id'))[0] == 0x77441c65b8f4767b
assert struct.unpack('<I', prop('chip-id'))[0] == 0x207
for name in ('GpuAddon', 'TrustCache', 'PackedRAMDisk'):
    assert prop(name) == bytes(16), name

addon = read('Payloads/kernel.macho.gpuaddon')
assert addon[:8] == b'NGPUADD2'
count, reserved, total = struct.unpack_from('<IIQ', addon, 8)
assert not reserved and total == len(addon)
at = 24
entries = {}
trust = read('Payloads/kernel.macho.trustcache')
for _ in range(count):
    namesize, mode, size, packed = struct.unpack_from('<IIQQ', addon, at)
    at += 24
    namebytes = addon[at:at+namesize]
    assert 0 < namesize <= 160 and namebytes[-1:] == b'\0'
    name = namebytes[:-1].decode()
    assert not name.startswith('/') and '..' not in name.split('/') and name not in entries
    at += (namesize+7) & ~7
    inflater = zlib.decompressobj()
    data = inflater.decompress(addon[at:at+packed]) + inflater.flush()
    assert inflater.eof and not inflater.unused_data and len(data) == size
    at += (packed+7) & ~7
    source = ROOT / 'build/adreno-metal-plugin' / name.removeprefix('addons/')
    if source.is_file():
        assert sha(data) == sha(source.read_bytes()), name
    entry = dict(size=size, mode=oct(mode), sha256=sha(data))
    if options.tag in ('mrr-r37-metal-byte8', 'mrr-r38-metal-byte32', 'mrr-r39-metal-bounds32', 'mrr-r40-metal-global32', 'mrr-r41-apriv-diag'):
        assert 'gpu-storage8-test=1' in args.split()
        if name.endswith('/NativeAdrenoMetal'):
            if options.tag in ('mrr-r39-metal-bounds32', 'mrr-r40-metal-global32', 'mrr-r41-apriv-diag'):
                assert b'facts src=%u dst=%u salt=%u len=%u/%u/%u' in data
            for marker in (b'BYTE8 qualification', b'BYTE8 %s bytes=%d/20480', b'TU_A650_STORAGE8_TEST'):
                assert marker in data, ('missing byte qualification', marker)
            import re
            header = (ROOT/'build/turnip-smoke/NativeTurnipShaders.h').read_text()
            words = re.search(r'kSpv_smoke_bytes_comp\[\] = \{(.*?)\};', header, re.S).group(1)
            spv = b''.join(struct.pack('<I', int(word, 16)) for word in re.findall(r'0x[0-9a-fA-F]+', words))
            assert spv and spv in data, 'final plugin lacks the validated byte shader'
            entry['byte_shader_sha256'] = sha(spv)
        if name.endswith('/libvulkan_freedreno.dylib'):
            assert b'TU_A650_STORAGE8_TEST' in data, 'old Turnip library packaged'
    if options.tag in ('mrr-r42-reference', 'mrr-r43-pace', 'mrr-r44-scanout'):
        assert 'gpu-storage8-test=1' not in args.split()
        assert 'diag=1' in args.split()
        assert name.startswith('addons/'), 'Unexpected daemon or unrelated addon entry'
        if name.endswith('/NativeAdrenoMetal'):
            for marker in (b'REF42 qualification', b'REF42 %s fill=%d c=%d tri=%d bad=%d', b'REF42 runtime'):
                assert marker in data, ('missing reference qualification', marker)
            assert b'BYTE8 qualification' not in data
            if options.tag == 'mrr-r44-scanout':
                assert b'P44 %llu/%llu' in data and b'scanout_opaque4' in data
                air=(ROOT/'build/turnip-smoke/scanout_opaque4.air').read_bytes()
                assert air in data, 'optimized AIR not embedded in final plugin'
                assert sha(air)==record['r44_air_sha256']

            import re
            header = (ROOT/'build/turnip-smoke/NativeTurnipShaders.h').read_text()
            checked = {}
            for shader in ('smoke_fill_comp', 'smoke_triangle_vert', 'smoke_triangle_frag'):
                words = re.search(r'kSpv_'+shader+r'\[\] = \{(.*?)\};', header, re.S).group(1)
                spv = b''.join(struct.pack('<I', int(word,16)) for word in re.findall(r'0x[0-9a-fA-F]+', words))
                assert spv and spv in data, ('missing real GPU test shader',shader)
                checked[shader] = sha(spv)
            entry['reference_gpu_test_shaders'] = checked
        if name.endswith('/libvulkan_freedreno.dylib'):
            assert b'TU_A650_STORAGE8_TEST' not in data, 'experimental byte-storage library packaged'
        if name.endswith('/gpu-build.json'):
            identity = json.loads(data)
            assert identity['component'] == '83b667824cb88c89473480cdf0c2c7276cd3ffc8'
            assert identity['bridge_component'] == '555b13d57e09bff70996a88cff64f1275256d5cf'
            assert identity['reference_runtime_tree']
            entry['reference_build_identity'] = identity
    if name.endswith('/Info.plist'):
        entry['plist'] = plistlib.loads(data)
    if name.endswith('.publish'):
        assert data == b'1\n'
    # Check actual CodeDirectory hashes against the packaged owner trust, not a shim codesign exit status.
    if name.endswith(('/NativeAdrenoMetal', '/libvulkan_freedreno.dylib')):
        assert mode == 0o755 and data[:4] == bytes.fromhex('cffaedfe')
        ncmds = struct.unpack_from('<I', data, 16)[0]
        off = 32
        signature = None
        for _ in range(ncmds):
            cmd, cmdsize = struct.unpack_from('<II', data, off)
            if cmd == 0x1d:
                start, length = struct.unpack_from('<II', data, off+8)
                signature = data[start:start+length]
            off += cmdsize
        assert signature is not None
        magic, length, blobs = struct.unpack_from('>III', signature)
        assert magic == 0xfade0cc0
        hashes = []
        for i in range(blobs):
            slot, offset = struct.unpack_from('>II', signature, 12+i*8)
            magic, length = struct.unpack_from('>II', signature, offset)
            if magic != 0xfade0c02:
                continue
            cd = signature[offset:offset+length]
            hash_off, ident, special, code_slots, limit = struct.unpack_from('>IIIII', cd, 16)
            hash_size, hash_type, platform, page = struct.unpack_from('4B', cd, 36)
            digest = {1: hashlib.sha1, 2: hashlib.sha256, 3: hashlib.sha256, 4: hashlib.sha384}[hash_type]
            assert page == 12 and code_slots == (limit+4095)//4096
            for j in range(code_slots):
                assert digest(data[j*4096:min((j+1)*4096, limit)]).digest()[:hash_size] == cd[hash_off+j*hash_size:hash_off+(j+1)*hash_size], (name, j)
            cdhash = digest(cd).digest()[:20]
            assert cdhash in trust, name
            hashes.append(cdhash.hex())
        assert hashes
        entry['verified_code_directories'] = hashes
    entries[name] = entry
assert at == total and 'addons/NativeAdrenoMetal.publish' in entries
assert IMAGE.stat().st_size == 208 * 1024 * 1024
# The original Apple trust modules remain byte-for-byte identical.
original = (ROOT/'build/original-static-system-trust/original-static-system.bundle').read_bytes()
assert sha(original) == '7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7'
def trust_modules(blob):
    count = struct.unpack_from('<I',blob)[0]
    offsets = list(struct.unpack_from('<%dI'%count,blob,4))+[len(blob)]
    return [blob[a:b] for a,b in zip(offsets,offsets[1:])]
original_modules = trust_modules(original)
final_modules = trust_modules(trust)
assert len(final_modules)==3 and final_modules[1:]==original_modules
assert struct.unpack_from('<I',final_modules[0],20)[0]==2, 'only plugin and Turnip owner hashes expected'
assert record['payload_kernel_sha256']=='dc0ec800bec97a4c6e801ceadb19825e30998c44862d8261ca98894d816cb2de'
assert record['adt_sha256']=='3840af88f8f4424d9a25b7e94779c0024f767b7300ee9eca003f452082a55303'
report = dict(image=str(IMAGE), sha256=sha(IMAGE.read_bytes()), bytes=IMAGE.stat().st_size,
              kernel_source_sha256=record['kernel_sha256'], build_payload_record=record,
              files=files, config_sha256=sha(config_bytes), kernel_args=args, args_bytes=len(args.encode()),
              args_with_runtime_max=len(args.encode())+159, adt_gpuaddon_placeholder=True,
              addon_entries=entries, hardware_execution=False, hardware_acceleration_verified=False)
REPORT.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
print('PASS: FAT, EFI architecture, menu, arguments, ADT handoff, addon contents and signed code pages. Hardware acceleration is NOT verified.')


"""Assemble and read back r33 using fresh local build products only."""
import hashlib
import json
import shutil
import struct
import subprocess
import tempfile
import tomllib
from pathlib import Path

BUILD = Path('/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29')
TASK = Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
OUTPUT = Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-keys-r33.img')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(image, name):
    return subprocess.check_output(['mtype', '-i', str(image), '::/EFI/UniXNU/' + name])

def adt_properties(data):
    props = {}
    def node(offset, parent):
        np, nc = struct.unpack_from('<II', data, offset)
        offset += 8
        current = {}
        for _ in range(np):
            key = data[offset:offset+32].rstrip(b'\0').decode()
            size = struct.unpack_from('<I', data, offset+32)[0] & 0x7fffffff
            offset += 36
            current[key] = data[offset:offset+size]
            offset += (size+3) & ~3
        path = parent + '/' + current.get('name', b'').rstrip(b'\0').decode().strip('/')
        props.update({path+':'+k:v for k,v in current.items()})
        for _ in range(nc):
            offset = node(offset, path)
        return offset
    assert node(0, '') == len(data)
    return props

source = BUILD / 'payload/payload.img'
record = json.loads((BUILD / 'payload/payload.json').read_text())
assert 'sheng-build-tag=mrr-r33-a650-submit-keys' in record['kernel_args']
assert sha(source.read_bytes()) == record['payload_sha256']
assert sha((BUILD / 'kernel/kernel.macho').read_bytes()) == record['kernel_sha256']
efi = {
    'UNIXNU.EFI': BUILD / 'package/Build/Out/AARCH64-DEBUG/UniXNU.efi',
    'DarwinBoot.efi': BUILD / 'tree/build/DarwinBoot/DEBUG_CLANGPDB/AARCH64/DarwinBoot.efi',
    'MrrButtonsDxe.efi': BUILD / 'tree/build/MrrButtonsPayload/DEBUG_CLANGPDB/AARCH64/MrrButtonsDxe.efi',
}
assert sha(efi['UNIXNU.EFI'].read_bytes()) == 'f270e93a801836a7b42f0ecec6af9dac2e9c9b884abdb5529e5d8b18ed998ee9'
assert sha(efi['DarwinBoot.efi'].read_bytes()) == 'a3c32dead8e6d1d53e9ea767728e004bf6b20d6886672169c4c316d47ece257a'
for name, path in efi.items():
    data = path.read_bytes()
    pe = struct.unpack_from('<I', data, 0x3c)[0]
    assert data[:2] == b'MZ' and data[pe:pe+4] == b'PE\0\0'
    assert struct.unpack_from('<H', data, pe+4)[0] == 0xaa64
    if name == 'MrrButtonsDxe.efi':
        assert struct.unpack_from('<H', data, pe+24+68)[0] == 11  # EFI boot service driver

assert not OUTPUT.exists(), f'refusing to overwrite {OUTPUT}'
shutil.copyfile(source, OUTPUT)
for name, path in efi.items():
    subprocess.run(['mcopy', '-o', '-i', str(OUTPUT), str(path), '::/EFI/UniXNU/'+name], check=True)
configuration = read(source, 'unixnu.toml').decode()
assert '[[driver]]' not in configuration
assert 'timeout = 3' in configuration
configuration = configuration.replace('timeout = 3', 'timeout = 10', 1)
configuration += '\n# The replacement connects its own console handle; do not reconnect the old one.\n[[driver]]\npath = "MrrButtonsDxe.efi"\nconnect = false\n'
with tempfile.TemporaryDirectory() as temporary:
    config_path = Path(temporary) / 'unixnu.toml'
    config_path.write_text(configuration)
    subprocess.run(['mcopy', '-o', '-i', str(OUTPUT), str(config_path), '::/EFI/UniXNU/unixnu.toml'], check=True)

expected = {
    'Payloads/kernel.macho': record['payload_kernel_sha256'],
    'Payloads/kernel.macho.adt': record['adt_sha256'],
    'Payloads/kernel.macho.trustcache': '7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7',
    'Payloads/scratch-data.img': '16975fb5fc39b2d99922d0a426ca219708c2b8c4a709f5bd26eac6e30a0bf946',
    'unixnu.toml': sha(configuration.encode()),
    **{name:sha(path.read_bytes()) for name,path in efi.items()},
}
files = {name:sha(read(OUTPUT, name)) for name in expected}
assert files == expected
config = tomllib.loads(read(OUTPUT, 'unixnu.toml').decode())
assert config['driver'] == [{'path':'MrrButtonsDxe.efi', 'connect':False}]
assert config['boot']['timeout'] == 10 and config['boot']['default'] == 'xnu'
entry = config['entry'][0]
assert entry['title'] == 'mrr-w29 r33: A650 submission and console input fix'
assert entry['args'] == record['kernel_args'] and len(entry['args'].encode()) < 1000
for argument in ('mrr-uefi-diag=1', 'pipa-gpu=11', 'pipa-ddr-vote=0', 'fb-wc=1', 'pipa-gpu-perf=7', 'mrr-touch=1', 'native-ufs-root=1', 'sheng-pmgr=2', 'sheng-build-tag=mrr-r33-a650-submit-keys'):
    assert entry['args'].split().count(argument) == 1
kernel = read(OUTPUT, 'Payloads/kernel.macho')
for marker in (b'NativeAdreno', b'MRR-W29 Goodix GT7382', b'NativeHidInput', b'MRR GPU mode=', b'MRR PERF copies=', b'MRR SCANOUT cache_requested=', b'MRR UEFI active,loaded,failed='):
    assert marker in kernel, marker
assert b'ShengHidInput' not in kernel
keys = read(OUTPUT, 'MrrButtonsDxe.efi')
assert bytes.fromhex('2b6fb3d351d5d4119a460090273fc14d') in keys
assert bytes.fromhex('2c6fb3d351d5d4119a460090273fc14d') not in keys
# Runtime diagnostics add at most 159 ASCII characters, including worst-case counts.
assert len(entry['args']) + 159 < 1000
unixnu = read(OUTPUT, 'UNIXNU.EFI')
assert 'mrr-uefi-error='.encode('utf-16le') in unixnu
for marker in ('UEFI %u active    injected %u loaded / %u failed    kits %u    acpi %u', 'Volume keys: choose     Power key: confirm'):
    assert marker.encode('utf-16le') in unixnu
seed = read(OUTPUT, 'Payloads/scratch-data.img')
assert seed[:8] == b'DBRDISK1' and struct.unpack_from('<Q', seed, 16)[0] == 8 << 30
adt = adt_properties(read(OUTPUT, 'Payloads/kernel.macho.adt'))
def prop(name):
    matches = [v for k,v in adt.items() if k.endswith(':'+name)]
    assert len(matches) == 1, name
    return matches[0]
assert struct.unpack('<Q', prop('unique-chip-id'))[0] == 0x77441c65b8f4767b
assert struct.unpack('<I', prop('chip-id'))[0] == 0x207
assert prop('PackedRAMDisk') == bytes(16) and prop('TrustCache') == bytes(16)
assert OUTPUT.stat().st_size == 208 * 1024 * 1024
assert subprocess.run(['mdir','-i',str(OUTPUT),'::/EFI/Boot'],capture_output=True).returncode != 0
report = {'image':str(OUTPUT), 'sha256':sha(OUTPUT.read_bytes()), 'bytes':OUTPUT.stat().st_size,
          'files':files, 'kernel_source_sha256':record['kernel_sha256'], 'old_cache_used':False,
          'hardware_execution':False, 'gpu_acceleration':False, 'menu_timeout_seconds':10}
Path(str(OUTPUT)+'.verified.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
print('PASS: r33 final FAT readback, fresh kernel, AARCH64 EFI, keypad config, identity, trust and seed')

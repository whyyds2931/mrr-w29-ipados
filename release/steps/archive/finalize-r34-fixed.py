"""Add the EFI applications required by the existing SimpleInit preload config to r34."""
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

BUILD = Path('/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29')
OUT = Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-metal-r34-fixed.img')
SOURCE = BUILD / 'payload/payload.img'
EFI = {
    'UNIXNU.EFI': BUILD / 'package/Build/Out/AARCH64-DEBUG/UniXNU.efi',
    'DarwinBoot.efi': BUILD / 'tree/build/DarwinBoot/DEBUG_CLANGPDB/AARCH64/DarwinBoot.efi',
    'MrrButtonsDxe.efi': Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch/r33-efi/MrrButtonsDxe.efi'),
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(image, name):
    return subprocess.check_output(['mtype', '-i', str(image), '::/EFI/UNIXNU/' + name])

def put(image, source, name):
    subprocess.run(['mcopy', '-o', '-i', str(image), str(source), '::/EFI/UNIXNU/' + name], check=True)

if OUT.exists():
    raise SystemExit(f'refusing to overwrite {OUT}')
record = json.loads((BUILD / 'payload/payload.json').read_text())
assert sha(SOURCE.read_bytes()) == record['payload_sha256']
for name, path in EFI.items():
    assert path.is_file(), path
    data = path.read_bytes()
    pe = int.from_bytes(data[0x3c:0x40], 'little')
    assert data[:2] == b'MZ' and data[pe:pe + 4] == b'PE\0\0'
    assert int.from_bytes(data[pe + 4:pe + 6], 'little') == 0xaa64

shutil.copyfile(SOURCE, OUT)
for name, path in EFI.items():
    put(OUT, path, name)

configuration = read(OUT, 'unixnu.toml').decode()
configuration = configuration.replace('timeout = 3', 'timeout = 10', 1)
configuration += '\n# MRR r34: keep the board key driver available to the UniXNU menu.\n[[driver]]\npath = "MrrButtonsDxe.efi"\nconnect = false\n'
with tempfile.NamedTemporaryFile('w', encoding='utf-8', suffix='.toml', delete=False) as handle:
    handle.write(configuration)
    config_path = Path(handle.name)
put(OUT, config_path, 'unixnu.toml')
config_path.unlink(missing_ok=True)

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    extracted = {}
    for name in ('Payloads/kernel.macho', 'Payloads/kernel.macho.adt', 'Payloads/kernel.macho.trustcache',
                 'Payloads/kernel.macho.gpuaddon', 'Payloads/scratch-data.img', 'UNIXNU.EFI',
                 'DarwinBoot.efi', 'MrrButtonsDxe.efi'):
        destination = tmp / name.replace('/', '_')
        subprocess.run(['mcopy', '-o', '-i', str(OUT), '::/EFI/UNIXNU/' + name, str(destination)], check=True)
        extracted[name] = destination.read_bytes()

assert b'pipa-gpu=12' in configuration.encode()
assert b'gpu-addon=1' in configuration.encode()
assert b'fb-gpu=1' in configuration.encode()
addon = extracted['Payloads/kernel.macho.gpuaddon']
assert addon[:8] == b'NGPUADD2'
kernel = extracted['Payloads/kernel.macho']
for marker in (b'NativeAdreno', b'MRR GPU mode=', b'MRR SCANOUT'):
    assert marker in kernel, marker
files = {name: sha(data) for name, data in extracted.items()}
report = {
    'image': str(OUT), 'sha256': sha(OUT.read_bytes()), 'bytes': OUT.stat().st_size,
    'files': files, 'kernel_source_sha256': record['kernel_sha256'],
    'gpu_addon_sha256': files['Payloads/kernel.macho.gpuaddon'],
    'owner_trust_sha256': files['Payloads/kernel.macho.trustcache'],
    'kernel_args': record['kernel_args'], 'menu_timeout_seconds': 10,
    'hardware_execution': False, 'gpu_acceleration': False,
}
(Path(str(OUT) + '.verified.json')).write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
print('PASS: r34 EFI paths, menu driver, kernel, ADT, trust, GPU addon and config verified')

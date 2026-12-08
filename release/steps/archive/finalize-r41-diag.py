"""Assemble required preload EFI and run the complete FAT readback audit before release."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

BUILD = Path('/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29')
TASK = Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
OUT = Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-metal-global32-r41-diag.img')
record = json.loads((BUILD/'payload/payload.json').read_text())
record['kernel_args'] = record['kernel_args'].replace('sheng-build-tag=mrr-r40-metal-global32', 'sheng-build-tag=mrr-r41-apriv-diag')
assert 'sheng-build-tag=mrr-r41-apriv-diag' in record['kernel_args'].split()
source = BUILD/'payload/payload.img'
assert hashlib.sha256(source.read_bytes()).hexdigest() == record['payload_sha256']
assert not OUT.exists(), f'refusing to overwrite {OUT}'
efi = {
    'UNIXNU.EFI': BUILD/'package/Build/Out/AARCH64-DEBUG/UniXNU.efi',
    'DarwinBoot.efi': BUILD/'tree/build/DarwinBoot/DEBUG_CLANGPDB/AARCH64/DarwinBoot.efi',
    'MrrButtonsDxe.efi': TASK/'r33-efi/MrrButtonsDxe.efi',
}
for path in efi.values():
    assert path.is_file(), path
shutil.copyfile(source, OUT)
for name, path in efi.items():
    subprocess.run(['mcopy','-o','-i',str(OUT),str(path),'::/EFI/UNIXNU/'+name], check=True)
configuration = subprocess.check_output(['mtype','-i',str(OUT),'::/EFI/UNIXNU/unixnu.toml']).decode()
config = tomllib.loads(configuration)
assert 'driver' not in config and config['boot']['timeout'] == 3
configuration = configuration.replace('sheng-build-tag=mrr-r40-metal-global32','sheng-build-tag=mrr-r41-apriv-diag',1)
configuration = configuration.replace('timeout = 3','timeout = 10',1)
old_title = config['entry'][0]['title']
configuration = configuration.replace('title = ' + json.dumps(old_title), 'title = "mrr-w29 r41: APRIV readback diagnostic"', 1)
configuration += '\n[[driver]]\npath = "MrrButtonsDxe.efi"\nconnect = false\n'
with tempfile.TemporaryDirectory() as temporary:
    path = Path(temporary)/'unixnu.toml'
    path.write_text(configuration)
    subprocess.run(['mcopy','-o','-i',str(OUT),str(path),'::/EFI/UNIXNU/unixnu.toml'],check=True)
snapshot = OUT.with_suffix('.payload.json')
snapshot.write_text(json.dumps(record,indent=2)+'\n')
subprocess.run([sys.executable,str(TASK/'audit-r34-fixed.py'),'--image',str(OUT),'--record',str(snapshot),
                '--report',str(OUT)+'.verified.json','--tag','mrr-r41-apriv-diag'],check=True)
print('READY:',OUT)


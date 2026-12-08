"""Flash only the verified fresh r30 payload to the identified MRR-W29."""
import hashlib
import json
import subprocess
from pathlib import Path

fb = r'H:\matepad-linux\out\platform-tools\fastboot.exe'
serial = 'UDT6R21714000933'
image = Path(r'H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-r30.img')
log = Path(__file__).with_name('r30-fastboot-flash.json')
records = []

def run(args, timeout=15):
    proc = subprocess.run([fb, '-s', serial, *args], capture_output=True, text=True, timeout=timeout)
    records.append(dict(args=args, returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr))
    log.write_text(json.dumps(records, indent=2), encoding='utf-8')
    print(proc.stdout + proc.stderr, flush=True)
    assert proc.returncode == 0
    return proc.stdout + proc.stderr

assert hashlib.sha256(image.read_bytes()).hexdigest() == '330a9e92c7e74b11989bee975912bdfdde2d0e13dd609b29322351ec063ccd81'
assert image.stat().st_size == 218103808
assert serial in run(['devices'])
assert 'product: kona' in run(['getvar', 'product'])
assert '0x57800000' in run(['getvar', 'partition-size:preload'])
result = run(['flash', 'preload', str(image)], 120)
assert 'Sending' in result and 'Writing' in result and result.count('OKAY') >= 2
print('PRELOAD FLASH VERIFIED; reboot separately after collector is waiting', flush=True)

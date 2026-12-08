"""Flash only the audited r43 preload, after manual entry to fastboot."""
import hashlib
import json
import subprocess
from pathlib import Path

fb = r'H:\matepad-linux\out\platform-tools\fastboot.exe'
serial = 'UDT6R21714000933'
image = Path(r'H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-reference-r43-pace.img')
expected = 'b028c3578a7634a29e77c6d142e6cbc615d4291420f093357f73b5244a778911'
records = []
log = Path(__file__).with_name('r43-fastboot-flash.json')


def run(args, timeout=15):
    result = subprocess.run([fb, '-s', serial, *args], capture_output=True, text=True, timeout=timeout)
    records.append(dict(args=args, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr))
    log.write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
    print(result.stdout + result.stderr, flush=True)
    assert result.returncode == 0
    return result.stdout + result.stderr


assert hashlib.sha256(image.read_bytes()).hexdigest() == expected
report = json.loads(Path(str(image) + '.verified.json').read_text())
assert report['sha256'] == expected and report['args_with_runtime_max'] < 1000
assert image.stat().st_size == 218103808
assert serial in run(['devices'])
assert 'product: kona' in run(['getvar', 'product'])
assert '0x57800000' in run(['getvar', 'partition-size:preload'])
result = run(['flash', 'preload', str(image)], 120)
assert 'Sending' in result and 'Writing' in result and result.count('OKAY') >= 2
print('Preload write acknowledged. Reboot and hardware qualification are separate steps.', flush=True)

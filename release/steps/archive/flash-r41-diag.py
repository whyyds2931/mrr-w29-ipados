"""Flash the audited r41 APRIV diagnostic preload only, after the MRR is manually in fastboot."""
import hashlib
import json
import subprocess
from pathlib import Path

fb = r'H:\matepad-linux\out\platform-tools\fastboot.exe'
serial = 'UDT6R21714000933'
image = Path(r'H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-global32-r41-diag.img')
expected = 'f471eb9b1a5dc4dea653455029fa4d0a29c9313e8e84e553023174bfa46a6a0d'
log = Path(__file__).with_name('r41-fastboot-flash.json')
records = []
def run(args, timeout=15):
    proc = subprocess.run([fb,'-s',serial,*args],capture_output=True,text=True,timeout=timeout)
    records.append(dict(args=args,returncode=proc.returncode,stdout=proc.stdout,stderr=proc.stderr))
    log.write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    print(proc.stdout+proc.stderr,flush=True)
    assert proc.returncode == 0
    return proc.stdout+proc.stderr

assert hashlib.sha256(image.read_bytes()).hexdigest() == expected
report = json.loads(Path(str(image)+'.verified.json').read_text())
assert report['sha256'] == expected and report['args_with_runtime_max'] < 1000
assert image.stat().st_size == 218103808
assert serial in run(['devices'])
assert 'product: kona' in run(['getvar','product'])
assert '0x57800000' in run(['getvar','partition-size:preload'])
result = run(['flash','preload',str(image)],120)
assert 'Sending' in result and 'Writing' in result and result.count('OKAY') >= 2
print('Preload write acknowledged by fastboot; hardware boot/Metal validation still pending. Reboot separately.',flush=True)


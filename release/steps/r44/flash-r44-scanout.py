"""Only flash the audited preload, verifying device identity and exact image first."""
import hashlib,json,subprocess
from pathlib import Path
fb=r'H:\matepad-linux\out\platform-tools\fastboot.exe'
serial='UDT6R21714000933'
image=Path(r'H:\matepad-linux\out\ipados-r1\payload-mrr-w29-a650-metal-r44-scanout.img')
expected='87a062cdba9cca66cfe2ed19b28546aeda3003e54469d2dfc5e67763498a30bd'
records=[]
log=Path(__file__).with_name('r44-fastboot-flash.json')
assert not log.exists(),'Preserve previous flash record'
def run(args,timeout=15):
    result=subprocess.run([fb,'-s',serial,*args],capture_output=True,text=True,timeout=timeout)
    records.append(dict(args=args,returncode=result.returncode,stdout=result.stdout,stderr=result.stderr))
    log.write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    print(result.stdout+result.stderr,flush=True)
    assert result.returncode==0
    return result.stdout+result.stderr
assert hashlib.sha256(image.read_bytes()).hexdigest()==expected
report=json.loads(Path(str(image)+'.verified.json').read_text())
assert report['sha256']==expected and report['args_with_runtime_max']<1000
assert image.stat().st_size==218103808
assert serial in run(['devices'])
assert 'product: kona' in run(['getvar','product'])
assert '0x57800000' in run(['getvar','partition-size:preload'])
result=run(['flash','preload',str(image)],120)
assert 'Sending' in result and 'Writing' in result and result.count('OKAY')>=2
run(['reboot'])
print('r44 preload written and reboot acknowledged; hardware validation remains required.')

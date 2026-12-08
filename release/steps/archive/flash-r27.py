import hashlib,json,subprocess,datetime
from pathlib import Path
fb=r'E:\mrr-w29-backup\tools\platform-tools\fastboot.exe'
serial='UDT6R21714000933'
image=Path(r'H:\matepad-linux\out\ipados-r1\payload-mrr-w29-touch-clock-r27.img')
log=Path(__file__).with_name('r27-fastboot-flash.json')
records=[]
def run(args,timeout=15):
    p=subprocess.run([fb,'-s',serial,*args],capture_output=True,text=True,timeout=timeout)
    records.append(dict(args=args,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr))
    log.write_text(json.dumps(records,indent=2),encoding='utf-8')
    print(p.stdout+p.stderr,flush=True)
    assert p.returncode==0
    return p.stdout+p.stderr
assert hashlib.sha256(image.read_bytes()).hexdigest()=='e6328e576b66d399edaf0c4c2fdce7350fee859381a3d9d6a7d62bfca1ded7a3'
assert image.stat().st_size==218103808
assert serial in run(['devices'])
assert 'product: kona' in run(['getvar','product'])
assert '0x57800000' in run(['getvar','partition-size:preload'])
result=run(['flash','preload',str(image)],120)
assert 'Sending' in result and 'Writing' in result and result.count('OKAY')>=2
print('PRELOAD FLASH VERIFIED; reboot separately after collector is waiting',flush=True)

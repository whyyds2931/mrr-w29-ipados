import json, subprocess
from pathlib import Path
fb=r'H:\matepad-linux\out\platform-tools\fastboot.exe'
records=[]
commands=[['devices']]
for args in commands:
    try:
        p=subprocess.run([fb,*args],capture_output=True,text=True,timeout=12)
        records.append(dict(args=args,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr))
    except subprocess.TimeoutExpired:
        records.append(dict(args=args,error='timeout after 12 seconds'))
Path(__file__).with_name('r40-fastboot-probe.json').write_text(json.dumps(records,indent=2)+'\n')
print(json.dumps(records,indent=2),flush=True)

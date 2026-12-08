import subprocess,json
from serial.tools import list_ports
fb=r'H:\matepad-linux\out\platform-tools\fastboot.exe'
report={'ports':[{'port':p.device,'vid':p.vid,'pid':p.pid,'serial':p.serial_number} for p in list_ports.comports()]}
try:
    p=subprocess.run([fb,'devices'],capture_output=True,text=True,timeout=12)
    report['fastboot']={'code':p.returncode,'out':p.stdout,'err':p.stderr}
except subprocess.TimeoutExpired:
    report['fastboot']={'timeout':True}
print(json.dumps(report,ensure_ascii=False,indent=2))

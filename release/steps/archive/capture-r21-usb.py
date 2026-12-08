"""Bounded read-only Windows capture; no control/reboot commands are sent."""
import datetime
import hashlib
import json
from pathlib import Path
import time
import serial
from serial.tools import list_ports

root = Path(__file__).parent / ('r21-usb-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
root.mkdir(exist_ok=False)
ports = [p for p in list_ports.comports() if p.vid == 0x1209 and p.pid == 0x316d and p.serial_number == 'MRRXNUUSBDEBUG']
assert len(ports) == 1, [(p.device, p.serial_number) for p in ports]
p = ports[0]
meta = dict(port=p.device, vid=p.vid, pid=p.pid, serial=p.serial_number,
            started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            image_sha256='bbf21bdc7119126ada9c7d2999828f2f074aca2ef65cbad5fc0604ff887596cb',
            commands_sent=[], duration_seconds=25)
data = bytearray()
try:
    with serial.Serial(p.device, 115200, timeout=0.3, write_timeout=1) as connection:
        deadline = time.monotonic() + 25
        with (root / 'raw.bin').open('xb') as out:
            while time.monotonic() < deadline:
                block = connection.read(min(max(connection.in_waiting, 1), 65536))
                if block:
                    out.write(block)
                    out.flush()
                    data.extend(block)
except Exception as exc:
    meta['error'] = repr(exc)
finally:
    meta.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    (root / 'metadata.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    (root / 'console.txt').write_text(data.decode('utf-8', errors='replace'), encoding='utf-8')
    print(root)
    print(json.dumps(meta, indent=2))

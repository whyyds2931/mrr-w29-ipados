"""Windows CDC capture plus bounded HELLO/PING/STATUS; never requests reboot."""
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import serial
from serial.tools import list_ports

codec_path = Path(r'\\wsl.localhost\Ubuntu-22.04\home\whyyds\ipados-research\repos\UniXNU-mrr_w29\package\QcomXnuUsbDebug\scripts\xnu_usb_control.py')
spec = importlib.util.spec_from_file_location('usb_codec', codec_path)
codec = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = codec
spec.loader.exec_module(codec)
root = Path(__file__).parent / ('r22-usb-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
root.mkdir(exist_ok=False)
meta = dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            image_sha256='8e86902d0ad67530968de26c403e301aac8f0683920d79881bde51bdd680e78f',
            commands=[], replies=[], purpose='boot console and read-only control validation')
data = bytearray()
extractor = codec.ReplyExtractor()
connection = None
try:
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        ports = [p for p in list_ports.comports() if p.vid == 0x1209 and p.pid == 0x316d and p.serial_number == 'MRRXNUUSBDEBUG']
        if len(ports) > 1:
            raise RuntimeError('Ambiguous device')
        if ports:
            p = ports[0]
            connection = serial.Serial(p.device, 115200, timeout=0.1, write_timeout=2)
            meta.update(port=p.device, serial=p.serial_number, vid=p.vid, pid=p.pid)
            break
        time.sleep(0.5)
    if connection is None:
        raise RuntimeError('Expected CDC did not attach within 90 seconds')
    with connection, (root / 'raw.bin').open('xb') as out:
        def receive(seconds):
            until = time.monotonic() + seconds
            found = []
            while time.monotonic() < until:
                block = connection.read(min(max(connection.in_waiting, 1), 65536))
                if block:
                    data.extend(block)
                    out.write(block)
                    out.flush()
                    for reply in extractor.feed(block):
                        codec.validate_reply(reply)
                        found.append(reply)
                        meta['replies'].append(dict(verb=reply.verb,status=reply.status,
                            session=f'{reply.session:016x}',seq=reply.seq,fields=reply.fields))
            return found
        def command(verb, session=0, seq=0):
            assert verb in ('HELLO', 'PING', 'STATUS')
            wire = codec.encode_request(verb, session, seq)
            meta['commands'].append(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),wire=wire.decode()))
            connection.write(wire)
            return receive(5)
        receive(10)
        hello = None
        for attempt in range(3):
            replies = command('HELLO')
            hello = next((r for r in replies if r.verb == 'HELLO' and r.status == 'OK'), None)
            if hello:
                break
        if hello:
            seq = int(hello.fields['last_seq'], 16) + 1
            command('PING', hello.session, seq)
            command('STATUS', hello.session, seq + 1)
        receive(15)
except Exception as exc:
    meta['error'] = repr(exc)
finally:
    if connection is not None and connection.is_open:
        connection.close()
    meta.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    (root / 'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    (root / 'console.txt').write_text(data.decode('utf-8',errors='replace'),encoding='utf-8')
    print(root)
    print(json.dumps(meta,indent=2))

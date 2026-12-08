"""Stream the exact device CDC logs and periodic read-only STATUS to disk."""
import argparse
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import serial
from serial.tools import list_ports

p=argparse.ArgumentParser()
p.add_argument('--image',type=Path,required=True)
p.add_argument('--seconds',type=int,default=240)
p.add_argument('--attach-timeout',type=int,default=120)
a=p.parse_args()
codec_path=Path(r'\\wsl.localhost\MRR-W29-Recovery-R34\home\whyyds\ipados-research\repos\UniXNU-mrr_w29\package\QcomXnuUsbDebug\scripts\xnu_usb_control.py')
spec=importlib.util.spec_from_file_location('usb_codec',codec_path)
codec=importlib.util.module_from_spec(spec);sys.modules[spec.name]=codec;spec.loader.exec_module(codec)
root=Path(__file__).parent/('mrr-live-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
root.mkdir(exist_ok=False)
meta=dict(started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),image=str(a.image),
          image_sha256=hashlib.sha256(a.image.read_bytes()).hexdigest(),commands=[],replies=[])
digest=hashlib.sha256();count=0;connection=None
extractor=codec.ReplyExtractor();session=0;seq=0
print(root,flush=True)
def record():
    meta.update(bytes=count,sha256=digest.hexdigest(),updated_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    (root/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
try:
    deadline=time.monotonic()+a.attach_timeout
    while time.monotonic()<deadline:
        ports=[port for port in list_ports.comports() if port.vid==0x1209 and port.pid==0x316d and port.serial_number=='MRRXNUUSBDEBUG']
        if len(ports)>1:raise RuntimeError('Ambiguous device')
        if ports:
            connection=serial.Serial(ports[0].device,115200,timeout=0.1,write_timeout=2)
            meta.update(port=ports[0].device,serial=ports[0].serial_number)
            break
        time.sleep(0.5)
    if connection is None:raise RuntimeError(f'CDC did not attach within {a.attach_timeout} seconds')
    with connection,(root/'raw.bin').open('xb') as raw,(root/'console.txt').open('x',encoding='utf-8') as text:
        deadline=time.monotonic()+a.seconds;query_at=time.monotonic()+8;record_at=0
        while time.monotonic()<deadline:
            block=connection.read(min(max(connection.in_waiting,1),65536))
            if block:
                digest.update(block);count+=len(block);raw.write(block);raw.flush()
                text.write(block.decode('utf-8',errors='replace'));text.flush()
                for reply in extractor.feed(block):
                    codec.validate_reply(reply)
                    meta['replies'].append(dict(verb=reply.verb,status=reply.status,session=f'{reply.session:016x}',seq=reply.seq,fields=reply.fields))
                    if reply.verb=='HELLO' and reply.status=='OK':
                        session=reply.session;seq=int(reply.fields['last_seq'],16)
            if time.monotonic()>=query_at:
                verb='STATUS' if session else 'HELLO'
                seq=seq+1 if session else 0
                wire=codec.encode_request(verb,session,seq)
                meta['commands'].append(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),wire=wire.decode()))
                connection.write(wire);query_at=time.monotonic()+30
            if time.monotonic()>=record_at:
                record();record_at=time.monotonic()+5
except Exception as exc:
    meta['error']=repr(exc)
finally:
    if connection is not None and connection.is_open:connection.close()
    meta['ended_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();record()
    print(json.dumps(meta,indent=2),flush=True)

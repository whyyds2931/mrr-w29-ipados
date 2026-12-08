import hashlib,json,os,time
from pathlib import Path
src=Path(r'C:\Users\聆语\AppData\Local\wsl\{4e08bc82-dec8-4f79-9fc2-1aa02819e9dc}\ext4.vhdx')
root=Path(r'E:\mrr-w29-backup\wsl-recovery-r34')
dst=root/'ext4-recovery.vhdx'
root.mkdir(exist_ok=False)
report={'source':str(src),'destination':str(dst),'bytes':src.stat().st_size,'phase':'copy'}
def save(): (root/'copy-status.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
digest=hashlib.sha256();done=0;last=0
with src.open('rb',buffering=0) as inf,dst.open('xb',buffering=0) as out:
    while block:=inf.read(8<<20):
        out.write(block);digest.update(block);done+=len(block)
        if time.monotonic()-last>10:
            last=time.monotonic();report['copied']=done;save();print(f'copy {done}/{report["bytes"]}',flush=True)
    os.fsync(out.fileno())
report.update(source_sha256=digest.hexdigest(),copied=done,phase='verify');save()
assert done==report['bytes']==dst.stat().st_size
verify=hashlib.sha256();done=0;last=0
with dst.open('rb',buffering=0) as inf:
    while block:=inf.read(8<<20):
        verify.update(block);done+=len(block)
        if time.monotonic()-last>10:
            last=time.monotonic();report['verified_bytes']=done;save();print(f'verify {done}/{report["bytes"]}',flush=True)
report.update(destination_sha256=verify.hexdigest(),verified_bytes=done)
assert report['source_sha256']==report['destination_sha256']
report['phase']='verified';save();print(json.dumps(report,indent=2),flush=True)

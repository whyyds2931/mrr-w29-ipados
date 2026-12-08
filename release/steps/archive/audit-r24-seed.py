import hashlib,json,struct,sys,uuid
from pathlib import Path
sys.path.insert(0,'/home/whyyds/ipados-research/.cache/apfs-reader')
from dissect.apfs import APFS
root=Path('/home/whyyds/ipados-research')
seed=root/'seeds/data-seed.dbr';b=seed.read_bytes()
assert hashlib.sha256(b).hexdigest()=='16975fb5fc39b2d99922d0a426ca219708c2b8c4a709f5bd26eac6e30a0bf946'
assert b[:8]==b'DBRDISK1'
version,block,size,count=struct.unpack_from('<IIQQ',b,8)
assert (version,block,size)==(1,4096,8<<30)
raw=root/'.cache/r24-tests/seed-apfs.img'
with raw.open('xb') as f:
    f.truncate(size);cursor=32+count*16;end=0
    for i in range(count):
        at,n=struct.unpack_from('<2Q',b,32+i*16)
        assert at>=end and at+n<=size and not (at|n)%4096 and cursor+n<=len(b)
        f.seek(at);f.write(b[cursor:cursor+n]);cursor+=n;end=at+n
    assert cursor==len(b)
with raw.open('rb') as f:
    apfs=APFS(f);volumes=[]
    for v in apfs.volumes:
        # APFS UUID is a byte string; uuid(bytes=...), not a Windows GUID.
        identifier=str(uuid.UUID(bytes=v.object.apfs_vol_uuid)).upper()
        volumes.append(dict(name=v.name,uuid=identifier,root_entries=[e.name for e in v.get('/').iterdir()]))
    assert any(v['uuid']=='04E7E14D-FAA4-4C36-95CA-75390B9BC0FE' for v in volumes)
result=dict(seed_sha256=hashlib.sha256(b).hexdigest(),logical_bytes=size,volumes=volumes)
raw.with_suffix('.audit.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))

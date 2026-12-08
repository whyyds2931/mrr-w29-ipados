"""Compare the effective configuration and ADT of two FAT payloads (read only)."""
import hashlib
import json
import struct
import subprocess
import sys
import tomllib


def read(image, name):
    return subprocess.check_output(['mtype', '-i', image, '::/EFI/UniXNU/' + name])


def adt(data):
    result = {}

    def node(offset, parent):
        nprops, nchildren = struct.unpack_from('<II', data, offset)
        offset += 8
        props = {}
        for _ in range(nprops):
            key = data[offset:offset + 32].rstrip(b'\0').decode()
            size = struct.unpack_from('<I', data, offset + 32)[0] & 0x7fffffff
            offset += 36
            props[key] = data[offset:offset + size]
            offset += (size + 3) & ~3
        name = props.get('name', b'').rstrip(b'\0').decode()
        path = parent.rstrip('/') + '/' + name.strip('/')
        for key, value in props.items():
            result[path + ':' + key] = value
        for _ in range(nchildren):
            offset = node(offset, path)
        return offset

    end = node(0, '')
    assert end == len(data), (end, len(data))
    return result


old, new = sys.argv[1:]
old_cfg = tomllib.loads(read(old, 'unixnu.toml').decode())
new_cfg = tomllib.loads(read(new, 'unixnu.toml').decode())
old_args = old_cfg['entry'][0]['args'].split()
new_args = new_cfg['entry'][0]['args'].split()
assert new_args.count('offline-mobile-graphics-load=1') == 1
assert [s for s in new_args if s != 'offline-mobile-graphics-load=1'] == old_args
assert new_cfg['entry'][0]['title'] == 'mrr-w29 r18: mobile graphics load'
normalized = dict(new_cfg['entry'][0])
normalized['args'] = old_cfg['entry'][0]['args']
normalized['title'] = old_cfg['entry'][0]['title']
assert normalized == old_cfg['entry'][0]
assert new_cfg['entry'][1:] == old_cfg['entry'][1:]
assert {k: v for k, v in new_cfg.items() if k != 'entry'} == {
    k: v for k, v in old_cfg.items() if k != 'entry'}
assert len(' '.join(new_args)) <= 1000
print(json.dumps({'added_args': [s for s in new_args if s not in old_args],
                  'removed_args': [s for s in old_args if s not in new_args],
                  'title': new_cfg['entry'][0]['title'],
                  'args_bytes': len(' '.join(new_args))}, indent=2))
old_adt = adt(read(old, 'Payloads/kernel.macho.adt'))
new_adt = adt(read(new, 'Payloads/kernel.macho.adt'))
for key in sorted(old_adt.keys() | new_adt.keys()):
    before, after = old_adt.get(key, b''), new_adt.get(key, b'')
    if before != after:
        assert key == '/device-tree/chosen:random-seed', key
        assert len(before) == len(after) == 256
        print('ADT difference:', key, '(fresh 256-byte build entropy only)')
assert b'ShengHidInput' not in read(new, 'Payloads/kernel.macho.adt')
for name in ('Payloads/kernel.macho', 'Payloads/kernel.macho.adt',
             'Payloads/kernel.macho.trustcache', 'Payloads/scratch-data.img',
             'UNIXNU.EFI', 'DarwinBoot.efi'):
    a, b = read(old, name), read(new, name)
    if not name.endswith('.adt'):
        assert a == b, name
    print(name, 'unchanged' if a == b else 'CHANGED', hashlib.sha256(b).hexdigest())
print('PASS: r18 effective display-load gate and retained boot inputs verified')

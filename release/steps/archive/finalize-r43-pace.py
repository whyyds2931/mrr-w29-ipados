"""r43: arm the display refresh tick on the audited r42 payload (arguments only).

The display port has no panel-vblank subclass: the compositor's vsync message is
sent by a work-loop timer that only exists when boot-arg vsync=<Hz> is set
(NativeLegacyDisplay.cpp, "vsync" comment block). No payload so far carried it,
so the render server never received a vsync on this device.

Nothing else changes: same kernel, same ADT, same GPU addon, same trust bundle.
"""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib

root = Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
task = Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
outdir = Path('/mnt/h/matepad-linux/out/ipados-r1')
source = outdir / 'payload-mrr-w29-a650-metal-reference-r42.img'
out = outdir / 'payload-mrr-w29-a650-metal-reference-r43-pace.img'
sha = lambda data: hashlib.sha256(data).hexdigest()

assert sha(source.read_bytes()) == '61958acb3787e0ded5c13e9b3e70741f8405880c731921808823f411a0559b67'
assert not out.exists(), 'Preserve existing candidate: ' + str(out)

record = json.loads(source.with_suffix('.payload.json').read_text())
tokens = record['kernel_args'].split()
assert 'vsync=' not in ' '.join(tokens), 'vsync already present'
tokens = [t.replace('sheng-build-tag=mrr-r42-reference', 'sheng-build-tag=mrr-r43-pace') for t in tokens]
assert any(t.startswith('sheng-build-tag=mrr-r43-pace') for t in tokens)
assert tokens.count('fb-gpu=1') == 1
tokens.append('vsync=60')
record['kernel_args'] = ' '.join(tokens)
record['r43_basis'] = 'r42 image unchanged except boot arguments: vsync=60 added (display refresh tick)'
record['r43_display_tick'] = {'boot_arg': 'vsync=60', 'source': 'drivers/GopFramebuffer/NativeLegacyDisplay.cpp'}

shutil.copyfile(source, out)

config = subprocess.check_output(['mtype', '-i', str(out), '::/EFI/UNIXNU/unixnu.toml']).decode()
parsed = tomllib.loads(config)
assert parsed['entry'][0]['args'] == json.loads(source.with_suffix('.payload.json').read_text())['kernel_args']
config = config.replace(parsed['entry'][0]['args'], record['kernel_args'], 1)
config = config.replace('title = ' + json.dumps(parsed['entry'][0]['title']),
                        'title = "mrr-w29 r43: r42 stack + display refresh tick"', 1)
with tempfile.TemporaryDirectory() as temporary:
    path = Path(temporary) / 'unixnu.toml'
    path.write_text(config)
    subprocess.run(['mcopy', '-o', '-i', str(out), str(path), '::/EFI/UNIXNU/unixnu.toml'], check=True)

record['payload_sha256'] = sha(out.read_bytes())
out.with_suffix('.payload.json').write_text(json.dumps(record, indent=2) + '\n')
subprocess.run([sys.executable, str(task / 'audit-r42-reference.py'), '--image', str(out),
                '--record', str(out.with_suffix('.payload.json')),
                '--report', str(out) + '.verified.json', '--tag', 'mrr-r43-pace'], check=True)
print('size', out.stat().st_size, 'args_bytes', len(record['kernel_args'].encode()))
print('sha256', record['payload_sha256'])
print('READY FOR PRELOAD VALIDATION:', out, flush=True)

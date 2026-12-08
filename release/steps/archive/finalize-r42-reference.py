"""Replace only graphics addon/trust/arguments in the audited r41 preload."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib

root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
outdir=Path('/mnt/h/matepad-linux/out/ipados-r1')
source=outdir/'payload-mrr-w29-a650-metal-global32-r41-diag.img'
out=outdir/'payload-mrr-w29-a650-metal-reference-r42.img'
sha=lambda data: hashlib.sha256(data).hexdigest()
assert sha(source.read_bytes())=='f471eb9b1a5dc4dea653455029fa4d0a29c9313e8e84e553023174bfa46a6a0d'
assert not out.exists(), 'Preserve existing candidate: '+str(out)
record=json.loads(source.with_suffix('.payload.json').read_text())
assert record['payload_kernel_sha256']=='dc0ec800bec97a4c6e801ceadb19825e30998c44862d8261ca98894d816cb2de'
tokens=record['kernel_args'].split()
assert tokens.count('gpu-storage8-test=1')==1
tokens.remove('gpu-storage8-test=1')
tokens=[t.replace('sheng-build-tag=mrr-r41-apriv-diag','sheng-build-tag=mrr-r42-reference') for t in tokens]
assert not any(t.startswith('diag=') for t in tokens)
tokens.append('diag=1')
record['kernel_args']=' '.join(tokens)
plugin=root/'build/adreno-metal-plugin'
addon=plugin/'mrr-r42-metal.gpuaddon'
trust=plugin/'owner-trust.bundle'
assert addon.is_file() and trust.is_file()
record['gpu_addon_sha256']=sha(addon.read_bytes())
record['trust_cache_sha256']=sha(trust.read_bytes())
record['r42_reference_inputs']=json.loads((task/'r42-build-inputs.json').read_text())
record['r42_source_root']=str(root)
record['r42_preserved_payload_image']=str(source)
shutil.copyfile(source,out)
for name,path in [('Payloads/kernel.macho.gpuaddon',addon),('Payloads/kernel.macho.trustcache',trust)]:
    subprocess.run(['mcopy','-o','-i',str(out),str(path),'::/EFI/UNIXNU/'+name],check=True)
config=subprocess.check_output(['mtype','-i',str(out),'::/EFI/UNIXNU/unixnu.toml']).decode()
parsed=tomllib.loads(config)
assert parsed['entry'][0]['args']==json.loads(source.with_suffix('.payload.json').read_text())['kernel_args']
config=config.replace(parsed['entry'][0]['args'],record['kernel_args'],1)
config=config.replace('title = '+json.dumps(parsed['entry'][0]['title']), 'title = "mrr-w29 r42: matched A650 Metal stack"',1)
with tempfile.TemporaryDirectory() as temporary:
    path=Path(temporary)/'unixnu.toml'
    path.write_text(config)
    subprocess.run(['mcopy','-o','-i',str(out),str(path),'::/EFI/UNIXNU/unixnu.toml'],check=True)
record['payload_sha256']=sha(out.read_bytes())
out.with_suffix('.payload.json').write_text(json.dumps(record,indent=2)+'\n')
subprocess.run([sys.executable,task/'audit-r42-reference.py','--image',out,'--record',out.with_suffix('.payload.json'),
                '--report',str(out)+'.verified.json','--tag','mrr-r42-reference'],check=True)
print('READY FOR PRELOAD VALIDATION:',out,flush=True)

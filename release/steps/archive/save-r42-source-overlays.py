"""Save exact isolated source modifications next to their input provenance."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
out=task/'r42-reference-inputs/source-overlays'
out.mkdir(exist_ok=True)
plugin=root/'drivers/AdrenoMetal'
patch=subprocess.check_output(['git','-C',str(plugin),'diff','HEAD','--binary'])
extra=subprocess.run(['git','diff','--no-index','--','/dev/null',str(plugin/'NativeMetalFailure.h')],capture_output=True)
assert extra.returncode==1
(out/'AdrenoMetal-tracked.patch').write_bytes(patch)
for name in ['drivers/AdrenoMetal/NativeMetalFailure.h','drivers/GopFramebuffer/NativeGOPWire.h',
             'scripts/build-adreno-metal-plugin.py','scripts/build-adreno-metal-bridge.py','scripts/build-turnip-darwin.py',
             'scripts/mesa_patch_identity.py','scripts/gen-turnip-smoke-shaders.py','scripts/make-owner-trust-bundle.py',
             'scripts/macho-self-bind-weak-imports.py','scripts/data/adreno-compiler-inputs.json',
             'patches/mesa/turnip-darwin-bo-retire-safe.patch']:
    path=out/name
    path.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(root/name,path)
files={str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file() and p.name!='sha256.json'}
(out/'sha256.json').write_text(json.dumps(files,indent=2)+'\n')
print('Saved exact reference source overlays:',len(files),'files')

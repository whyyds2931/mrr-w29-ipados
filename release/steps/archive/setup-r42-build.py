"""Stage only userspace sources in an isolated exact-reference checkout."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess

base = Path('/home/whyyds/ipados-research')
root = base/'reference-r42/UniXNU'
active = base/'repos/UniXNU'
task = Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
def run(*args, **kw):
    return subprocess.run([str(a) for a in args], check=True, **kw)

carry = base/'repos/UniXNU-gts7xlwifi/docs/host-patches/unixnu-main'
for pattern, includes in [('0002*', ['patches/mesa/turnip-darwin-bo-retire-safe.patch','scripts/data/adreno-compiler-inputs.json']),
                          ('0003*', ['patches/mesa/turnip-darwin-bo-retire-safe.patch','scripts/macho-self-bind-weak-imports.py'])]:
    patch = next(carry.glob(pattern))
    opts = ['--include='+p for p in includes]
    marker = root/('.r42-'+pattern[:4]+'-applied')
    reverse = subprocess.run(['git','apply','--reverse','--check',*opts,str(patch)],cwd=root,capture_output=True)
    if not marker.exists() and reverse.returncode:
        run('git','apply','--check',*opts,patch,cwd=root)
        run('git','apply',*opts,patch,cwd=root)
    marker.touch()

pins = json.loads((root/'scripts/data/adreno-compiler-inputs.json').read_text())
mesa = root/'.cache/mesa-work'
if not mesa.exists():
    run('git','init','-q',mesa)
    source = (active/'.cache/mesa-work').resolve()
    (mesa/'.git/objects/info/alternates').write_text(str(source/'.git/objects')+'\n')
    if (source/'.git/shallow').is_file():
        shutil.copyfile(source/'.git/shallow',mesa/'.git/shallow')
    run('git','-C',mesa,'sparse-checkout','init','--cone')
    run('git','-C',mesa,'sparse-checkout','set',*pins['mesa']['sparse_directories'])
    run('git','-C',mesa,'checkout','--detach',pins['mesa']['commit'])
    for name in pins['patches']:
        run('git','-C',mesa,'apply','--check',root/name)
        run('git','-C',mesa,'apply',root/name)

# Use the running kernel's ABI headers, not a different board's kernel build.
for name in ['drivers/Adreno740','kits/AdrenoPM4']:
    dest = root/name
    if dest.exists() and not any(dest.iterdir()):
        dest.rmdir()
    if not dest.exists():
        shutil.copytree(active/name,dest,ignore=shutil.ignore_patterns('.git'))
for name in ['.cache/mesa-venv']:
    dest = root/name
    if not dest.exists():
        dest.symlink_to((active/name).resolve(),target_is_directory=True)
(root/'build').mkdir(exist_ok=True)

# Host-only cross compiler/signature support. Keep the historical runtime bridge.
for name in ['scripts/build-turnip-darwin.py','scripts/mesa_patch_identity.py','scripts/build-adreno-metal-plugin.py']:
    dest = root/name
    backup = dest.with_suffix(dest.suffix+'.reference')
    if not backup.exists():
        shutil.copyfile(dest,backup)
    shutil.copyfile(active/name,dest)

# The old bridge has no new-version sidecar: record its actual pin + patched tree.
plugin_builder = root/'scripts/build-adreno-metal-plugin.py'
s = plugin_builder.read_text()
s = s.replace("bridge_identity = json.loads(BRIDGE.with_suffix('.a.json').read_text())['identity']", """runtime_source = ROOT / '.cache/gpu-reference/metal2vulkan'
runtime_pin = subprocess.check_output(['git', '-C', str(runtime_source), 'rev-parse', 'HEAD'], text=True).strip()
index_env = dict(os.environ, GIT_INDEX_FILE=str(ROOT / 'build/r42-runtime-identity.index'))
subprocess.run(['git','-C',str(runtime_source),'read-tree','HEAD'],env=index_env,check=True)
subprocess.run(['git','-C',str(runtime_source),'add','-A'],env=index_env,check=True)
runtime_tree = subprocess.check_output(['git','-C',str(runtime_source),'write-tree'],env=index_env,text=True).strip()
Path(index_env['GIT_INDEX_FILE']).unlink()
bridge_identity = {'component': runtime_pin, 'runtime': hashlib.sha256((runtime_pin+'\\n'+runtime_tree).encode()).hexdigest()[:32]}
manifest['reference_runtime_tree'] = runtime_tree""")
plugin_builder.write_text(s)
report = {'root':str(root), 'kernel_reused':'r41', 'mesa_pin':pins['mesa']['commit'],
          'mesa_patches':pins['patches'], 'host_recipe_files':{}, 'abi_headers':{}}
for name in ['scripts/build-turnip-darwin.py','scripts/build-adreno-metal-plugin.py','scripts/build-adreno-metal-bridge.py']:
    report['host_recipe_files'][name] = hashlib.sha256((root/name).read_bytes()).hexdigest()
for name in ['NativeAdrenoABI.h','NativeAdrenoClient.h']:
    report['abi_headers'][name] = hashlib.sha256((root/'drivers/Adreno740'/name).read_bytes()).hexdigest()
(task/'r42-build-inputs.json').write_text(json.dumps(report,indent=2)+'\n')
print('Isolated reference source and host recipe ready',flush=True)

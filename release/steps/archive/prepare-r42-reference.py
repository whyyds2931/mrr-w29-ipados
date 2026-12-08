"""Create isolated userspace sources; never mutate the current MRR build."""
from pathlib import Path
import io
import json
import subprocess
import tarfile

task = Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
active = Path('/home/whyyds/ipados-research/repos/UniXNU')
root = Path('/home/whyyds/ipados-research/reference-r42/UniXNU')

def extract(archive, dest):
    if dest.exists() and not any(dest.iterdir()):
        dest.rmdir()
    assert not dest.exists(), dest
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=archive, mode='r:*') as tar:
        members = tar.getmembers()
        prefix = members[0].name.split('/')[0] + '/'
        for member in members:
            if member.name.rstrip('/') == prefix.rstrip('/'):
                continue
            assert member.name.startswith(prefix), member.name
            member.name = member.name[len(prefix):]
            tar.extract(member, dest, filter='data')

if not root.exists():
    with (task/'r42-reference-inputs/core.tar.gz').open('rb') as archive:
        extract(archive, root)
runtime = root/'.cache/gpu-reference/metal2vulkan'
if not runtime.exists():
    with (task/'r42-reference-inputs/runtime.tar.gz').open('rb') as archive:
        extract(archive, runtime)
pin = '555b13d57e09bff70996a88cff64f1275256d5cf'
subprocess.run(['git', 'init', '-q', str(runtime)], check=True)
# The GitHub tree response echoes the requested commit as sha; resolve the
# original fetched Git commit's actual tree rather than treating it as a tree.
expected_tree = subprocess.check_output(['git','-C',str(runtime),'rev-parse',pin+'^{tree}'],text=True).strip()
if not (runtime/'.git/index').exists():
    subprocess.run(['git', '-C', str(runtime), '-c', 'core.autocrlf=false', 'add', '-f', '.'], check=True)
actual_tree = subprocess.check_output(['git','-C',str(runtime),'write-tree'],text=True).strip()
assert actual_tree == expected_tree, (actual_tree, expected_tree)
subprocess.run(['git','-C',str(runtime),'update-ref','--no-deref','HEAD',pin],check=True)
# Import the original commit object and validate its identity, without inventing HEAD.
print('Runtime tree verified:', actual_tree, flush=True)
plugin = root/'drivers/AdrenoMetal'
if plugin.exists():
    plugin.rmdir()  # archive's empty submodule placeholder only
subprocess.run(['git','clone','--shared','--no-checkout',str(active/'drivers/AdrenoMetal'),str(plugin)],check=True)
subprocess.run(['git','-C',str(plugin),'checkout','--detach','83b667824cb88c89473480cdf0c2c7276cd3ffc8'],check=True)
for patch in sorted((active.parent/'UniXNU-gts7xlwifi/docs/host-patches/adreno-metal-main').glob('*.patch')):
    subprocess.run(['git','-C',str(plugin),'apply','--check',str(patch)],check=True)
    subprocess.run(['git','-C',str(plugin),'apply',str(patch)],check=True)
print('Matched frontend and T970 userspace carries prepared:', root, flush=True)

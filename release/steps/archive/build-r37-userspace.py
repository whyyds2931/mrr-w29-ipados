import os
import subprocess
from pathlib import Path

root=Path('/home/whyyds/ipados-research/repos/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
env=os.environ.copy()
env.update(UNIXNU_SDKROOT='/home/whyyds/ipados-research/metal-r34/ios-sdks/iPhoneOS17.5.sdk',
           CROSS_CLANG='/opt/unixnu-linux/llvm/bin/clang',CROSS_CLANGXX='/opt/unixnu-linux/llvm/bin/clang++',
           CROSS_EXTRA_FLAGS='--ld-path=/usr/lib/llvm-21/bin/ld64.lld -Wl,-platform_version,ios,17.0,17.5')
env['PATH']='/home/whyyds/ipados-research/metal-r34/host-tools:/home/whyyds/ipados-research/metal-r34/py311-bin:/root/.cargo/bin:/home/whyyds/.cargo/bin:/usr/lib/llvm-21/bin:/usr/local/bin:/usr/bin:/bin'
python='/home/whyyds/ipados-research/metal-r34/py311-bin/python3'
source=root/'out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29/tree/.cache/gpu-reference/metal2vulkan'
commands=[
    [python,'scripts/porting-record.py','check','--device','../UniXNU-mrr_w29'],
    [python,'scripts/build-adreno-metal-plugin.py','--target','ios','--no-replay','--reuse-bridge','--translator-source',str(source)],
    [python,'scripts/make-owner-trust-bundle.py','--no-daemon'],
    [python,'scripts/make-gpu-addon.py','--publish','--no-daemon',str(root/'build/adreno-metal-plugin/mrr-r37-metal.gpuaddon')],
]
with (task/'r37-userspace-build.log').open('w') as log:
    for command in commands:
        print('Running',command[1],flush=True)
        subprocess.run(command,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
print('r37 frontend and signed addon ready',flush=True)

"""Build the matched userspace stack without replacing the active MRR build."""
import os
import subprocess
import sys
from pathlib import Path
root = Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
task = Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
env = os.environ.copy()
env.update(UNIXNU_SDKROOT='/home/whyyds/ipados-research/metal-r34/ios-sdks/iPhoneOS17.5.sdk',
           UNIXNU_DARWIN_LINKER='/usr/lib/llvm-21/bin/ld64.lld', UNIXNU_SDK_VERSION='17.5',
           CROSS_CLANG='/opt/unixnu-linux/llvm/bin/clang', CROSS_CLANGXX='/opt/unixnu-linux/llvm/bin/clang++',
           CROSS_EXTRA_FLAGS='--ld-path=/usr/lib/llvm-21/bin/ld64.lld -Wl,-platform_version,ios,17.0,17.5',
           CARGO_NET_OFFLINE='true')
env['PATH']='/home/whyyds/ipados-research/repos/UniXNU/build/r37-host-tools:/home/whyyds/ipados-research/metal-r34/glslang-tools-16.7.0/bin:/home/whyyds/ipados-research/metal-r34/host-tools:/home/whyyds/ipados-research/metal-r34/py311-bin:/root/.cargo/bin:/home/whyyds/.cargo/bin:/usr/lib/llvm-21/bin:/usr/local/bin:/usr/bin:/bin'
python='/home/whyyds/ipados-research/metal-r34/py311-bin/python3'
mode = sys.argv[1]
commands = {
    'bridge': [('scripts/build-adreno-metal-bridge.py',['--target','ios'])],
    'turnip': [('scripts/gen-turnip-smoke-shaders.py',[]),('scripts/build-turnip-darwin.py',['--target','ios'])],
    'frontend': [('scripts/build-adreno-metal-plugin.py',['--target','ios','--no-replay']),
                 ('scripts/make-owner-trust-bundle.py',['--no-daemon']),
                 ('scripts/make-gpu-addon.py',['--publish','--no-daemon',str(root/'build/adreno-metal-plugin/mrr-r42-metal.gpuaddon')])],
}[mode]
(root/'build').mkdir(exist_ok=True)
with (task/f'r42-{mode}-build.log').open('w') as log:
    for script,args in commands:
        print('Running',script,flush=True)
        result = subprocess.run([python,script,*args],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
        if result.returncode:
            print((task/f'r42-{mode}-build.log').read_text()[-6000:],flush=True)
            raise SystemExit(result.returncode)
print('r42 '+mode+' completed; hardware validation remains required',flush=True)

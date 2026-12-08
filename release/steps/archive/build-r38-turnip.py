import os, subprocess
from pathlib import Path
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
env=os.environ.copy()
env.update(UNIXNU_SDKROOT='/home/whyyds/ipados-research/metal-r34/ios-sdks/iPhoneOS17.5.sdk',
           UNIXNU_DARWIN_LINKER='/usr/lib/llvm-21/bin/ld64.lld',UNIXNU_SDK_VERSION='17.5',
           CROSS_CLANG='/opt/unixnu-linux/llvm/bin/clang',CROSS_CLANGXX='/opt/unixnu-linux/llvm/bin/clang++')
env['PATH']='/home/whyyds/ipados-research/repos/UniXNU/build/r37-host-tools:/home/whyyds/ipados-research/metal-r34/glslang-tools-16.7.0/bin:/home/whyyds/ipados-research/metal-r34/host-tools:/home/whyyds/ipados-research/metal-r34/py311-bin:/root/.cargo/bin:/home/whyyds/.cargo/bin:/usr/lib/llvm-21/bin:/usr/local/bin:/usr/bin:/bin'
python='/home/whyyds/ipados-research/metal-r34/py311-bin/python3'
with (task/'r38-turnip-build.log').open('w') as log:
    for script,args in [('scripts/porting-record.py',['check','--device','../UniXNU-mrr_w29']),
                        ('scripts/gen-turnip-smoke-shaders.py',[]),
                        ('scripts/build-turnip-darwin.py',['--target','ios'])]:
        print('Running',script,flush=True)
        subprocess.run([python,script,*args],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
print('r38 Turnip build passed',flush=True)

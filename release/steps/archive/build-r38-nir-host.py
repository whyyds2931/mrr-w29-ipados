from pathlib import Path
import os,subprocess
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
out=root/'build/mesa-nir-host'
env=os.environ.copy()
env['PATH']=str(root/'.cache/mesa-venv/bin')+':/home/whyyds/ipados-research/metal-r34/glslang-tools-16.7.0/bin:/usr/bin:/bin'
env.update(CC='/usr/bin/clang',CXX='/usr/bin/clang++')
args=[str(root/'.cache/mesa-venv/bin/meson'),'setup',str(out),str((root/'.cache/mesa-work').resolve()),
      '-Dgallium-drivers=','-Dvulkan-drivers=freedreno','-Dfreedreno-kmds=kgsl','-Dplatforms=','-Dglx=disabled','-Degl=disabled',
      '-Dgbm=disabled','-Dopengl=false','-Dgles1=disabled','-Dgles2=disabled','-Dllvm=disabled',
      '-Dshared-glapi=disabled','-Dbuild-tests=true','-Dtools=','-Dvideo-codecs=',
      '-Dlibunwind=disabled','-Dlmsensors=disabled','-Dvalgrind=disabled','-Dzstd=disabled',
      '-Dbuildtype=debugoptimized','-Db_ndebug=false','--wrap-mode=nodownload']
with (task/'r38-nir-host-build.log').open('w') as log:
    if (out/'build.ninja').exists(): args[2:2] = ['--reconfigure', '--clearcache']
    subprocess.run(args,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    subprocess.run(['ninja','-C',str(out),'-j6','src/compiler/nir/nir_tests'],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
print('Native NIR debug validation harness ready',flush=True)

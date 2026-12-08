from pathlib import Path
import shlex,subprocess,shutil
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
mesa=(root/'.cache/mesa-work').resolve();build=root/'build/mesa-nir-host'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
work=root/'build/r39-ir3-probe';work.mkdir(exist_ok=True)
src=(mesa/'src/freedreno/vulkan/tu_shader.cc').read_text();a=src.index('/* A650 has no qualified typed R8 storage path.');z=src.index('static bool\nlower_ssbo_descriptor_instr(',a)
(work/'actual-lowering.h').write_text(src[a:z])
shutil.copy2(task/'r39-ir3-probe.cpp',work/'probe.cpp')
commands=subprocess.check_output(['ninja','-C',str(build),'-t','commands','src/compiler/nir/nir_tests'],text=True).splitlines()
compile=shlex.split(next(s for s in commands if ' -c ' in s and s.rstrip().endswith('tests/builder_tests.cpp')))
for i in range(len(compile)):
    if compile[i].endswith('tests/builder_tests.cpp'):compile[i]=str(work/'probe.cpp')
    elif i and compile[i-1]=='-o':compile[i]=str(work/'probe.o')
    elif i and compile[i-1] in ['-MF','-MQ']:compile[i]=str(work/'probe.d')
compile.extend(['-I'+str(work),'-I'+str(mesa/'src/freedreno'),'-I'+str(build/'src/freedreno'),'-I'+str(mesa/'src/freedreno/common'),'-I'+str(build/'src/freedreno/common')])
commands=subprocess.check_output(['ninja','-C',str(build),'-t','commands','src/freedreno/ir3/ir3_disasm'],text=True).splitlines()
link=shlex.split(commands[-1]);link=[x for x in link if not x.endswith('.o')];link.insert(1,str(work/'probe.o'));link[link.index('-o')+1]=str(work/'probe')
with (task/'r39-ir3-probe.log').open('w') as log:
    for command in [compile,link,[str(work/'probe')]]:
        subprocess.run(command,cwd=build,stdout=log,stderr=subprocess.STDOUT,check=True)
print('Full IR3 probe completed',flush=True)

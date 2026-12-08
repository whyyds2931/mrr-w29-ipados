from pathlib import Path
import shlex,subprocess,shutil
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
mesa=(root/'.cache/mesa-work').resolve()
build=root/'build/mesa-nir-host'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
work=root/'build/r38-nir-tests';work.mkdir(exist_ok=True)
source=(mesa/'src/freedreno/vulkan/tu_shader.cc').read_text()
start=source.index('/* A650 has no qualified typed R8 storage path.')
end=source.index('static bool\nlower_ssbo_descriptor_instr(',start)
(work/'r38-actual-lowering.h').write_text(source[start:end])
source=(mesa/'src/freedreno/ir3/ir3_nir.c').read_text()
start=source.index('static bool\nir3_nir_lower_ssbo_size_filter(')
end=source.index('&ssbo_size_to_bytes_shift);\n}',start)+len('&ssbo_size_to_bytes_shift);\n}')
(work/'r38-actual-size-lowering.h').write_text(source[start:end])
shutil.copy2(task/'r38-nir-tests.cpp',work/'test.cpp')
commands=subprocess.check_output(['ninja','-C',str(build),'-t','commands','src/compiler/nir/nir_tests'],text=True).splitlines()
compile=shlex.split(next(line for line in commands if ' -c ' in line and line.rstrip().endswith('tests/builder_tests.cpp')))
for i in range(len(compile)):
    if compile[i].endswith('tests/builder_tests.cpp'):compile[i]=str(work/'test.cpp')
    elif i and compile[i-1]=='-o':compile[i]=str(work/'test.o')
    elif i and compile[i-1] in ['-MF','-MQ']:compile[i]=str(work/'test.d')
compile.extend(['-I'+str(work),'-I'+str(mesa/'src/compiler/nir/tests')])
link=shlex.split(commands[-1])
assert '-o' in link and not any(t in link for t in ['&&',';','|'])
link=[t for t in link if not t.endswith('.o') and 'libnir_opt_algebraic_pattern_test_' not in t
      and t not in ['-Wl,--whole-archive','-Wl,--no-whole-archive']]
link[link.index('-o')+1]=str(work/'test')
link.insert(1,str(work/'test.o'))
with (task/'r38-nir-tests.log').open('w') as log:
    for command in [compile,link,[str(work/'test'),'--gtest_filter=A650Bytes.*']]:
        subprocess.run(command,cwd=build,stdout=log,stderr=subprocess.STDOUT,check=True)
print((task/'r38-nir-tests.log').read_text(),flush=True)

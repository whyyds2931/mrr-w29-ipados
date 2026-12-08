from pathlib import Path
import difflib, shutil, subprocess, tempfile
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
mesa=(root/'.cache/mesa-work').resolve()
patch=root/'patches/mesa/turnip-darwin-a650-global-storage.patch'
files=['src/freedreno/vulkan/tu_device.cc','src/freedreno/vulkan/tu_shader.cc','src/freedreno/vulkan/tu_descriptor_set.cc']
with tempfile.TemporaryDirectory() as tmp:
    temp=Path(tmp)
    for f in files:
        (temp/f).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(mesa/f,temp/f)
    subprocess.run(['git','apply','--reverse',str(patch)],cwd=temp,check=True)
    before={f:(temp/f).read_text() for f in files}
    p=mesa/files[1];s=p.read_text()
    old='nir_ule(b, offset, nir_iadd_imm(b, size, -(int)(bits / 8)))'
    assert s.count(old)==1
    s=s.replace(old,'nir_uge(b, nir_iadd_imm(b, size, -(int)(bits / 8)), offset)')
    old='                                 .write_mask = nir_intrinsic_write_mask(use_intr),\n'
    assert s.count(old)==1
    s=s.replace(old,'')
    p.write_text(s)
    result=''
    for f in files:
        result+='diff --git a/'+f+' b/'+f+'\n'+''.join(difflib.unified_diff(before[f].splitlines(True),(mesa/f).read_text().splitlines(True),fromfile='a/'+f,tofile='b/'+f))
    patch.write_text(result)
subprocess.run(['git','apply','--reverse','--check',str(patch)],cwd=mesa,check=True)
print('r40 compile APIs corrected; sparse masks handled by original scalarization')

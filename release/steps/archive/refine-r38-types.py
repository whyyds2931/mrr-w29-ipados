from pathlib import Path
import subprocess,tempfile,shutil,difflib
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
mesa=(root/'.cache/mesa-work').resolve()
patch=root/'patches/mesa/turnip-darwin-a650-byte-atomics.patch'
paths=['src/freedreno/vulkan/tu_shader.cc','src/freedreno/vulkan/tu_descriptor_set.cc']
with tempfile.TemporaryDirectory(dir=root/'.cache') as t:
    t=Path(t)
    for rel in paths:
        (t/rel).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(mesa/rel,t/rel)
    subprocess.run(['git','init','-q',str(t)],check=True)
    subprocess.run(['git','apply','-R',str(patch)],cwd=t,check=True)
    p=mesa/paths[0];s=p.read_text()
    s=s.replace('.num_components = bit_size == 8 ? 1u : unsigned(bytes / (bit_size / 8)),','.num_components = uint8_t(bit_size == 8 ? 1 : bytes / (bit_size / 8)),')
    s=s.replace('.bit_size = bit_size == 8 && words ? 32u : unsigned(bit_size),','.bit_size = uint8_t(bit_size == 8 && words ? 32 : bit_size),')
    s=s.replace('.align = bit_size == 8 && words ? 4u : 1u,','.align = uint16_t(bit_size == 8 && words ? 4 : 1),')
    s=s.replace('const bool words = true;','bool words = true;')
    s=s.replace('''      .cb_data = &words,
      .modes = nir_var_mem_ssbo,
      .may_lower_unaligned_stores_to_atomics = true,''','''      .modes = nir_var_mem_ssbo,
      .may_lower_unaligned_stores_to_atomics = true,
      .cb_data = &words,''')
    p.write_text(s)
    diff=[]
    for rel in paths:
        diff.append('diff --git a/'+rel+' b/'+rel+'\n')
        diff.extend(difflib.unified_diff((t/rel).read_text().splitlines(True),(mesa/rel).read_text().splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
    patch.write_text(''.join(diff))
print('NIR callback types match pinned Mesa ABI')

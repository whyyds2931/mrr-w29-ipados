from pathlib import Path
import difflib
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
rel='src/freedreno/vulkan/tu_device.cc'
p=root/'.cache/mesa-work'/rel
before=p.read_text()
old='      (TU_DEBUG(COMPUTE_ROUND_ROBIN) << 1u);'
new='''      (TU_DEBUG(COMPUTE_ROUND_ROBIN) << 1u) |
      /* Descriptor layout is different with the A650 byte-storage opt-in. */
      (uint64_t(device->info->props.storage_8bit) << 2u);'''
assert before.count(old)==1
after=before.replace(old,new);p.write_text(after)
with (root/'patches/mesa/turnip-darwin-a650-storage8-test.patch').open('a') as f:
    f.write('diff --git a/'+rel+' b/'+rel+'\n')
    f.writelines(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
host=root/'build/r37-host-tools';host.mkdir(exist_ok=True)
(host/'nm').symlink_to('/usr/bin/llvm-nm')
p=task/'build-r37-turnip.py';s=p.read_text().replace("env['PATH']='", "env['PATH']='"+str(host)+':');p.write_text(s)
print('Cache identity separated; native Mach-O symbol reader configured')

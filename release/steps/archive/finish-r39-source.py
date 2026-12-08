from pathlib import Path
import difflib,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
mesa=(root/'.cache/mesa-work').resolve()
p=mesa/'src/freedreno/vulkan/tu_shader.cc';old=p.read_text();s=old
block='''   if (fd_dev_gpu_id(&dev->physical_device->dev_id) == 650 &&
       dev->physical_device->info->props.storage_8bit) {
      assert(dev->physical_device->info->props.max_storage_buffer_range_bytes < (1u << 30));
      tu_nir_lower_a650_bytes(nir);
   }

   ir3_finalize_nir(dev->compiler, &nir_options, nir);'''
assert s.count(block)==1
s=s.replace(block,'''   ir3_finalize_nir(dev->compiler, &nir_options, nir);

   /* Like descriptor selection below, byte emulation must see the final
    * memory access bit sizes after the load/store vectorizer. Its data
    * operations use slot 0; slot 1 is reserved for R32 bounds queries. */
   if (fd_dev_gpu_id(&dev->physical_device->dev_id) == 650 &&
       dev->physical_device->info->props.storage_8bit) {
      assert(dev->physical_device->info->props.max_storage_buffer_range_bytes < (1u << 30));
      tu_nir_lower_a650_bytes(nir);
   }''')
s=s.replace('byte bounds; the actual memory operations use the original R32 descriptor.', 'byte bounds (query-only R32 on A650); data uses the original R32 descriptor.')
s=s.replace('nir_def *r8 = nir_bindless_resource_ir3(', 'nir_def *bounds = nir_bindless_resource_ir3(')
s=s.replace('/* ir3_finalize_nir will multiply this RESINFO by four (R32 convention).', '/* ir3_nir_lower_variant will multiply RESINFO by four (R32 convention).')
s=s.replace('nir_get_ssbo_size(b, 32, r8, .access = access)', 'nir_get_ssbo_size(b, 32, bounds, .access = access)')
p.write_text(s)
rel='src/freedreno/vulkan/tu_shader.cc'
patch=root/'patches/mesa/turnip-darwin-a650-r32-bounds.patch'
with patch.open('a') as f:
    f.write('diff --git a/'+rel+' b/'+rel+'\n'+''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='a/'+rel,tofile='b/'+rel)))
for p in [root/'drivers/AdrenoMetal/README.md',root/'docs/drivers/adreno-metal.md',root.parent/'UniXNU-mrr_w29/docs/30-r39-metal-bounds32.md',Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/roadmap/r39_metal_bounds32.md')]:
    with p.open('a') as f:f.write('\nByte lowering now runs after IR3 finalization/load-store vectorization, just before descriptor selection, so it sees the final access sizes. The IR3 size-to-byte conversion happens later in variant lowering.\n')
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(root.parent/'UniXNU-mrr_w29')],check=True)

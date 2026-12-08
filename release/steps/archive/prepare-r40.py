from pathlib import Path
import difflib,json,shutil,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU');dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS');mesa=(root/'.cache/mesa-work').resolve()
backup=root/'build/adreno-metal-plugin-r39-preserved';assert not backup.exists()
shutil.copytree(root/'build/adreno-metal-plugin',backup)
files=['src/freedreno/vulkan/tu_device.cc','src/freedreno/vulkan/tu_shader.cc','src/freedreno/vulkan/tu_descriptor_set.cc']
before={f:(mesa/f).read_text() for f in files}
def replace(s,a,b):
    assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
s=before[files[0]]
s=replace(s,'''          debug_get_bool_option("TU_A650_STORAGE8_TEST", false))
         device->dev_info.props.storage_8bit = true;''','''          debug_get_bool_option("TU_A650_STORAGE8_TEST", false)) {
         device->dev_info.props.storage_8bit = true;
         /* A650 byte qualification uses software descriptor lookup and
          * bounded global memory operations, not RESINFO/RESBASE. */
         device->enable_ssbo_emulation = true;
      }''')
(mesa/files[0]).write_text(s)
s=before[files[2]]
s=replace(s,'''      fdl6_buffer_view_init<CHIP>(dst, PIPE_FORMAT_R32_UINT, tu_swiz(X, Y, Z, W), va, word_range, 1, ssbo_emulation_mode);
      dst += FDL6_TEX_CONST_DWORDS;''','''      fdl6_buffer_view_init<CHIP>(dst, PIPE_FORMAT_R32_UINT, tu_swiz(X, Y, Z, W), va, word_range, 1, ssbo_emulation_mode);
      /* Software metadata in descriptor padding. Words 11/12 already carry
       * the exact VA for Mesa's SSBO emulation; word 13 retains the original
       * byte range, including partial words. Dynamic binds adjust VA only. */
      if (fd_dev_gpu_id(&device->physical_device->dev_id) == 650 && info->props.storage_8bit)
         dst[13] = range;
      dst += FDL6_TEX_CONST_DWORDS;''')
(mesa/files[2]).write_text(s)
s=before[files[1]]
s=replace(s,'.num_components = uint8_t(bit_size == 8 ? 1 : bytes / (bit_size / 8)),','.num_components = 1,')
a=s.index('static nir_def *\na650_byte_size(');z=s.index('static void\ntu_nir_lower_a650_bytes(',a)
s=s[:a]+'''/* Normalize offset units before scalarization and aligned-word lowering. */
static bool
a650_byte_offsets(nir_builder *b, nir_intrinsic_instr *intr, void *)
{
   switch (intr->intrinsic) {
   case nir_intrinsic_load_ssbo:
   case nir_intrinsic_store_ssbo:
   case nir_intrinsic_ssbo_atomic:
   case nir_intrinsic_ssbo_atomic_swap:
      break;
   default: return false;
   }
   unsigned shift = nir_intrinsic_offset_shift(intr);
   if (!shift) return false;
   b->cursor = nir_before_instr(&intr->instr);
   nir_io_offset offset = { .def = nir_ishl_imm(b, nir_get_io_offset_src(intr)->ssa, shift), .shift = 0 };
   nir_set_io_offset(intr, offset);
   return true;
}

/* Guard original scalar accesses before byte stores expand to word atomics.
 * This permits the valid byte in a partial final word without allowing an
 * original 32-bit access to cross the logical range. Null ranges discard
 * writes and return zero. Subtraction avoids overflow in offset+width. */
static bool
a650_guard_bytes(nir_builder *b, nir_intrinsic_instr *intr, void *)
{
   const bool load = intr->intrinsic == nir_intrinsic_load_ssbo;
   const bool store = intr->intrinsic == nir_intrinsic_store_ssbo;
   const bool atomic = intr->intrinsic == nir_intrinsic_ssbo_atomic ||
                       intr->intrinsic == nir_intrinsic_ssbo_atomic_swap;
   if (!load && !store && !atomic) return false;
   b->cursor = nir_before_instr(&intr->instr);
   unsigned bits = store ? intr->src[0].ssa->bit_size : intr->def.bit_size;
   assert(atomic || intr->num_components == 1);
   nir_def *size = nir_get_ssbo_size(b, 32, nir_get_io_index_src(intr)->ssa);
   nir_def *offset = nir_get_io_offset_src(intr)->ssa;
   nir_def *valid = nir_iand(b, nir_uge_imm(b, size, bits / 8),
      nir_ule(b, offset, nir_iadd_imm(b, size, -(int)(bits / 8))));
   nir_push_if(b, valid);
   nir_instr *clone = nir_instr_clone(b->shader, &intr->instr);
   nir_builder_instr_insert(b, clone);
   nir_def *value = !store ? nir_instr_def(clone) : NULL;
   nir_push_else(b, NULL);
   nir_def *zero = !store ? nir_imm_intN_t(b, 0, bits) : NULL;
   nir_pop_if(b, NULL);
   if (!store) nir_def_rewrite_uses(&intr->def, nir_if_phi(b, value, zero));
   nir_instr_remove(&intr->instr);
   return true;
}

'''+s[z:]
s=replace(s,'''tu_nir_lower_a650_bytes(nir_shader *nir)
{
   nir_lower_mem_access_bit_sizes_options scalar''','''tu_nir_lower_a650_bytes(nir_shader *nir)
{
   NIR_PASS(_, nir, nir_shader_intrinsics_pass, a650_byte_offsets,
            nir_metadata_control_flow, NULL);
   nir_lower_mem_access_bit_sizes_options scalar''')
s=replace(s,'''build_ssbo_global_addr(nir_builder *b,
                       nir_intrinsic_instr *bindless,
                       struct tu_shader *shader,
                       bool load_shader_consts_via_preamble,
                       const struct ir3_const_allocations *const_allocs)''','''build_ssbo_descriptor_words(nir_builder *b,
                       nir_intrinsic_instr *bindless,
                       struct tu_shader *shader,
                       bool load_shader_consts_via_preamble,
                       const struct ir3_const_allocations *const_allocs,
                       unsigned word, unsigned components)''')
s=replace(s,'''      11 * 4);
   nir_def *descriptor_words = nir_load_global_ir3(
      b, 2, 32, nir_pack_64_2x32(b, set_base), descriptor_offset,''','''      word * 4);
   nir_def *descriptor_words = nir_load_global_ir3(
      b, components, 32, nir_pack_64_2x32(b, set_base), descriptor_offset,''')
s=replace(s,'''   return nir_pack_64_2x32(b, descriptor_words);
}

struct lower_ssbo_address_size_state''','''   return descriptor_words;
}

static nir_def *
build_ssbo_global_addr(nir_builder *b, nir_intrinsic_instr *bindless,
                      struct tu_shader *shader, bool preamble,
                      const struct ir3_const_allocations *const_allocs)
{
   return nir_pack_64_2x32(b, build_ssbo_descriptor_words(
      b, bindless, shader, preamble, const_allocs, 11, 2));
}

struct lower_ssbo_address_size_state''')
s=replace(s,'''   bool load_shader_consts_via_preamble;
};

static bool
lower_ssbo_address_size''','''   bool load_shader_consts_via_preamble;
   bool a650_exact_size;
};

static bool
lower_ssbo_address_size''')
s=replace(s,'''               offset, .access = nir_intrinsic_access(use_intr));''','''               offset, .access = nir_intrinsic_access(use_intr),
               .align_mul = nir_intrinsic_align_mul(use_intr),
               .align_offset = nir_intrinsic_align_offset(use_intr));''')
s=replace(s,'''                                 .access = nir_intrinsic_access(use_intr));''','''                                 .access = nir_intrinsic_access(use_intr),
                                 .write_mask = nir_intrinsic_write_mask(use_intr),
                                 .align_mul = nir_intrinsic_align_mul(use_intr),
                                 .align_offset = nir_intrinsic_align_offset(use_intr));''')
s=replace(s,'''      nir_def *ssbo_size =
         build_ssbo_size_from_resbase(b, nir_get_io_index_src(intr)->ssa);''','''      nir_def *ssbo_size = state->a650_exact_size
         ? build_ssbo_descriptor_words(b, get_ssbo_bindless(intr), state->shader,
              state->load_shader_consts_via_preamble, state->const_allocs, 13, 1)
         : build_ssbo_size_from_resbase(b, nir_get_io_index_src(intr)->ssa);''')
s=replace(s,'''   if (dev->physical_device->enable_ssbo_emulation) {
      nir_lower_ssbo_options options = {
         .native_offset = true,
         .min_ssbo_size = dev->compiler->info->props.max_storage_buffer_range_bytes,
         .bounds_check = true,
      };''','''   if (dev->physical_device->enable_ssbo_emulation) {
      const bool a650_bytes = fd_dev_gpu_id(&dev->physical_device->dev_id) == 650 &&
                              dev->physical_device->info->props.storage_8bit;
      nir_lower_ssbo_options options = {
         .native_offset = true,
         .min_ssbo_size = a650_bytes ? 0 : dev->compiler->info->props.max_storage_buffer_range_bytes,
         /* A650 original scalar accesses were bounded before byte expansion.
          * Rechecking a whole generated word would reject a valid tail byte. */
         .bounds_check = !a650_bytes,
      };''')
s=replace(s,'''         .load_shader_consts_via_preamble =
            dev->compiler->info->props.load_shader_consts_via_preamble,
      };''','''         .load_shader_consts_via_preamble =
            dev->compiler->info->props.load_shader_consts_via_preamble,
         .a650_exact_size = a650_bytes,
      };''')
s=s.replace('Descriptor 1 is used ONLY for RESINFO\n * byte bounds (query-only R32 on A650); data uses the original R32 descriptor.', 'Descriptor addresses and exact ranges are loaded from software metadata;\n * all data accesses are lowered through Mesa SSBO-to-global conversion.')
(mesa/files[1]).write_text(s)
patch=''
for f in files:
    after=(mesa/f).read_text();patch+='diff --git a/'+f+' b/'+f+'\n'+''.join(difflib.unified_diff(before[f].splitlines(True),after.splitlines(True),fromfile='a/'+f,tofile='b/'+f))
(root/'patches/mesa/turnip-darwin-a650-global-storage.patch').write_text(patch)
p=root/'scripts/data/adreno-compiler-inputs.json';pins=json.loads(p.read_text());pins['patches'].append('patches/mesa/turnip-darwin-a650-global-storage.patch');p.write_text(json.dumps(pins,indent=2)+'\n')
p=dev/'board.toml';s=p.read_text();assert 'mrr-r39-metal-bounds32' in s;p.write_text(s.replace('mrr-r39-metal-bounds32','mrr-r40-metal-global32'))
text='''# r40 A650 bounded global storage candidate\n\nStatus: source candidate; builds and hardware pending.\n\nr39 completed six GPU tasks but failed8535/10240 first-round bytes. Recorded\nlengths256/512/32 differ from2048/2048/259, while push constants and the first\ninput byte/word agree. This does not establish one exact hardware root cause.\n\nr40 uses Mesa's existing SSBO-to-global machinery for all A650 opted-in storage\naccesses. Shader constants carry descriptor-set base addresses; descriptor words\n11/12 contain the exact buffer VA and word13 its unrounded byte range. Dynamic\nbinds use Mesa's existing VA adjustment. A650 never emits RESBASE (A7xx-only)\nor RESINFO for these accesses. Every original scalar load/store/atomic is\nguarded with an overflow-safe exact-range check before byte stores expand into\nmasked word atomics. Invalid accesses return0/drop writes; the valid byte at\nthe end of a partial word remains accessible. Native global access alignment\nand write masks are preserved. No new hardware register values or kernel changes.\n\nThe20,480-byte real qualification remains mandatory before Metal opens. No\nclaim of successful acceleration until actual GPU readback and scanout pass.\n'''
(task/'roadmap/r40_metal_global32.md').write_text(text);(dev/'docs/31-r40-metal-global32.md').write_text(text)
p=dev/'porting.toml';s=p.read_text();i=s.index('  "r39: ');s=s[:i]+'  "r40: r39实机8535/10240且数组长度异常。改用Mesa已有SSBO-to-global通路，元数据11/12为VA、13为原始字节长度，保留动态偏移；在字节转换前按真实范围保护每个原始标量读写/原子操作，避免尾字节丢失。不使用A7xx RESBASE，无新寄存器和内核改动，仍保留真实GPU资格校验。构建和实机待验证；见 docs/31-r40-metal-global32.md。",\n'+s[i:];p.write_text(s)
for f in ['drivers/AdrenoMetal/README.md','docs/drivers/adreno-metal.md']:
    p=root/f;p.write_text(p.read_text()+'\n\n## MRR r40 bounded global storage candidate\n\nA650 opts into existing Mesa SSBO-to-global lowering. Descriptor metadata supplies exact VA/range without hardware RESINFO/RESBASE. Original scalar accesses are bounded before byte-to-word expansion; dynamic VA adjustment, alignment and write masks are preserved. The real byte qualification is still mandatory, and r39 did not pass. Hardware results remain pending.\n')
p=root/'docs/zh/drivers/adreno-metal.md';p.write_text(p.read_text()+'\n\n## r40 全局地址访问候选\n\nA650采用Mesa已有SSBO-to-global转换，直接从描述符元数据读取VA和精确长度，避免硬件RESINFO/RESBASE。在字节扩展前保护原始标量访问，保留动态偏移、对齐和写掩码；真实GPU校验仍为硬门。r39未通过，r40实机结果待验证。\n')
for name in ['build-r39-turnip.py','build-r39-userspace.py','build-r39.py','finalize-r39.py','verify-r39-final.py','record-r39-ready.py']:
    s=(task/'.scratch'/name).read_text().replace('r39','r40').replace('metal-bounds32','metal-global32').replace('r38','r38')
    (task/'.scratch'/name.replace('r39','r40')).write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r40 candidate prepared',flush=True)

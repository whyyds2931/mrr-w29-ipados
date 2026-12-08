from pathlib import Path
import difflib, json, shutil
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
mesa=(root/'.cache/mesa-work').resolve()
backup=root/'build/adreno-metal-plugin-r37-preserved'
assert not backup.exists()
shutil.copytree(root/'build/adreno-metal-plugin',backup)
shutil.copy2(root/'build/mesa-tu-ios/src/freedreno/vulkan/libvulkan_freedreno.dylib',backup/'r37-turnip.dylib')
patch=[]
for rel in ['src/freedreno/vulkan/tu_shader.cc','src/freedreno/vulkan/tu_descriptor_set.cc']:
    p=mesa/rel;old=p.read_text();new=old
    if rel.endswith('tu_shader.cc'):
        anchor='static bool\nlower_ssbo_descriptor_instr('
        assert new.count(anchor)==1
        new=new.replace(anchor,(task/'r38-nir-byte-lowering.cc').read_text()+anchor)
        anchor='   ir3_finalize_nir(dev->compiler, &nir_options, nir);'
        assert new.count(anchor)==1
        new=new.replace(anchor,'''   if (fd_dev_gpu_id(&dev->physical_device->dev_id) == 650 &&
       dev->physical_device->info->props.storage_8bit) {
      assert(dev->physical_device->info->props.max_storage_buffer_range_bytes < (1u << 30));
      tu_nir_lower_a650_bytes(nir);
   }

'''+anchor)
    else:
        anchor='''      fdl6_buffer_view_init<CHIP>(dst, PIPE_FORMAT_R32_UINT, tu_swiz(X, Y, Z, W), va, range, 1, ssbo_emulation_mode);'''
        assert new.count(anchor)==1
        new=new.replace(anchor,'''      /* A650 byte emulation needs the final containing word even for a
       * partial descriptor range. Byte accesses are guarded using the exact
       * R8 range before NIR lowers them to aligned loads/masked atomics. */
      const uint32_t word_range =
         fd_dev_gpu_id(&device->physical_device->dev_id) == 650 && info->props.storage_8bit
            ? align(range, 4) : range;
      fdl6_buffer_view_init<CHIP>(dst, PIPE_FORMAT_R32_UINT, tu_swiz(X, Y, Z, W), va, word_range, 1, ssbo_emulation_mode);''')
    p.write_text(new)
    patch.append('diff --git a/'+rel+' b/'+rel+'\n')
    patch.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
patchname='patches/mesa/turnip-darwin-a650-byte-atomics.patch'
(root/patchname).write_text(''.join(patch))
p=root/'scripts/data/adreno-compiler-inputs.json';j=json.loads(p.read_text());assert patchname not in j['patches'];j['patches'].append(patchname);p.write_text(json.dumps(j,indent=2)+'\n')
front=root/'drivers/AdrenoMetal'
p=front/'NativeTurnipSmoke.h';s=p.read_text();s=s.replace('    int byteVerified = -1, byteStage = 0;', '''    int byteVerified = -1, byteStage = 0;
    unsigned byteGood[5] = {}, byteFirst[5] = {~0u,~0u,~0u,~0u,~0u};
    unsigned byteExpected[5] = {}, byteActual[5] = {};''')
s=s.replace('byteComputeTest(d, mark, out.byteStage, out.bytePending)', 'byteComputeTest(d, mark, out.byteStage, out.bytePending, out)')
s=s.replace('coreFeatures.shaderStorageBufferArrayDynamicIndexing = VK_TRUE;', 'coreFeatures.shaderStorageBufferArrayDynamicIndexing = VK_TRUE;\n        coreFeatures.robustBufferAccess = VK_TRUE;')
p.write_text(s)
p=front/'NativeTurnipByteTest.h';s=p.read_text().replace('int &stage, bool &pending)', 'int &stage, bool &pending, Result &out)')
s=s.replace('i == 4 ? 1024u : bytes', 'i == 4 ? 259u : bytes')
s=s.replace('            if (d.begin() != VK_SUCCESS)', '            expected[1][513] = 0; // robust OOB read, including the partial final word\n            if (d.begin() != VK_SUCCESS)')
old='''                for (unsigned i = 0; i < bytes; ++i)
                    good += reinterpret_cast<volatile uint8_t *>(b[j].words)[i] == expected[j][i];'''
new='''                for (unsigned i = 0; i < bytes; ++i) {
                    const unsigned actual = reinterpret_cast<volatile uint8_t *>(b[j].words)[i];
                    if (actual == expected[j][i]) { ++good; ++out.byteGood[j]; }
                    else if (out.byteFirst[j] == ~0u) {
                        out.byteFirst[j] = i; out.byteExpected[j] = expected[j][i]; out.byteActual[j] = actual;
                    }
                }'''
assert s.count(old)==1;s=s.replace(old,new);p.write_text(s)
p=front/'shaders/smoke_bytes.comp';s=p.read_text()
s=s.replace('uint8_t y = uint8_t(x + p.salt + uint(x != wordByte));', '''uint8_t y = uint8_t(x + p.salt + uint(x != wordByte) +
                        uint(buffers[p.sourceIndex].v.length() != 2048) +
                        uint(dynamicOutput.v.length() != 259));''')
s=s.replace('    dynamicOutput.v[3 + i] = uint8_t(x ^ p.salt);', '''    dynamicOutput.v[3 + i] = uint8_t(x ^ p.salt);
    if (i == 255) {
        dynamicOutput.v[259] = uint8_t(238); // discarded, same word as last valid bytes
        buffers[p.destIndex].v[513] = dynamicOutput.v[259]; // must read zero
    }''');p.write_text(s)
p=front/'NativeAdrenoMetalPlugin.mm';s=p.read_text()
old='''                nativeMetalFailure(*probe, "BYTE8 qualification", result);'''
new='''                char details[768];
                size_t used = snprintf(details, sizeof details, "%s error=%.95s", result, turnip::gFirstError);
                for (unsigned i = 0; i < 5 && used < sizeof details; ++i)
                    used += snprintf(details + used, sizeof details - used, " b%u good=%u first=%x want=%02x got=%02x",
                                     i, test.byteGood[i], test.byteFirst[i], test.byteExpected[i], test.byteActual[i]);
                nativeMetalFailure(*probe, "BYTE8 qualification", details);'''
assert s.count(old)==1;s=s.replace(old,new);p.write_text(s)
p=dev/'board.toml';s=p.read_text();assert 'mrr-r37-metal-byte8' in s;p.write_text(s.replace('mrr-r37-metal-byte8','mrr-r38-metal-byte32'))
p=dev/'porting.toml';s=p.read_text();anchor='  "r37: 对照';assert s.count(anchor)==1
s=s.replace(anchor,'  "r38: r37 实机 GPU 字节任务已退休（sub6/6），首轮仅5506/10240字节正确；该实验未通过，Metal未发布。改用 Mesa NIR 对齐32位读与掩码原子写，字节操作以R8 RESINFO精确范围作边界检查，补尾字节R32描述符，保留真实长度。新增259字节动态范围和OOB检查，记录各缓冲区首个不匹配。禁止把构建结果当作实机通过。",\n'+anchor);p.write_text(s)
for name in ['build-r37-turnip.py','build-r37-userspace.py','build-r37.py','verify-r37-final.py','finalize-r37.py']:
    s=(task/name).read_text().replace('r37','r38').replace('metal-byte8','metal-byte32')
    (task/name.replace('r37','r38')).write_text(s)
p=task/'audit-r34-fixed.py';s=p.read_text().replace("'mrr-r37-metal-byte8')", "'mrr-r37-metal-byte8', 'mrr-r38-metal-byte32')").replace("options.tag == 'mrr-r37-metal-byte8'", "options.tag in ('mrr-r37-metal-byte8', 'mrr-r38-metal-byte32')");p.write_text(s)
print('r38 bounded aligned-word byte lowering and readback diagnostics prepared')

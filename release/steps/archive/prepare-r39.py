from pathlib import Path
import difflib,json,shutil,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
mesa=(root/'.cache/mesa-work').resolve()
backup=root/'build/adreno-metal-plugin-r38-preserved'
assert not backup.exists()
shutil.copytree(root/'build/adreno-metal-plugin',backup)
def replace(path,old,new):
    s=path.read_text(); assert s.count(old)==1,(path,old,s.count(old)); path.write_text(s.replace(old,new))
p=mesa/'src/freedreno/vulkan/tu_descriptor_set.cc';before=p.read_text()
replace(p,'''   if (info->props.storage_8bit) {
      fdl6_buffer_view_init<CHIP>(dst, PIPE_FORMAT_R8_UINT, tu_swiz(X, Y, Z, W), va, range, 1, ssbo_emulation_mode);''', '''   if (info->props.storage_8bit) {
      if (fd_dev_gpu_id(&device->physical_device->dev_id) == 650) {
         /* Query-only descriptor: one R32 element represents one logical
          * byte. No load/store may use this descriptor. Keep byte bounds on
          * the A650 R32 RESINFO path, including a partial final data word.
          * r38's R8 RESINFO-based qualification failed on hardware. */
         assert(info->props.max_storage_buffer_range_bytes < (1u << 30));
         fdl6_buffer_view_init<CHIP>(dst, PIPE_FORMAT_R32_UINT, tu_swiz(X, Y, Z, W), va, range * 4u, 1, ssbo_emulation_mode);
      } else {
         fdl6_buffer_view_init<CHIP>(dst, PIPE_FORMAT_R8_UINT, tu_swiz(X, Y, Z, W), va, range, 1, ssbo_emulation_mode);
      }''')
rel='src/freedreno/vulkan/tu_descriptor_set.cc'
patch='diff --git a/'+rel+' b/'+rel+'\n'+''.join(difflib.unified_diff(before.splitlines(True),p.read_text().splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
(root/'patches/mesa/turnip-darwin-a650-r32-bounds.patch').write_text(patch)
p=root/'scripts/data/adreno-compiler-inputs.json'; pins=json.loads(p.read_text())
# Preserve the manifest's existing structure and append the new patch in order.
def append_patch(obj):
    if isinstance(obj,list) and 'patches/mesa/turnip-darwin-a650-byte-atomics.patch' in obj:
        obj.append('patches/mesa/turnip-darwin-a650-r32-bounds.patch'); return True
    if isinstance(obj,dict): return any(append_patch(v) for v in obj.values())
    return False
assert append_patch(pins),pins
p.write_text(json.dumps(pins,indent=2)+'\n')
p=root/'drivers/AdrenoMetal/shaders/smoke_bytes.comp'
replace(p,'layout(push_constant) uniform Params', 'layout(set=0, binding=5, std430) buffer Facts { uint v[]; } facts;\nlayout(push_constant) uniform Params')
replace(p,'    uint i = gl_GlobalInvocationID.x;', '''    uint i = gl_GlobalInvocationID.x;
    if (i == 0) {
        facts.v[504] = p.sourceIndex;
        facts.v[505] = p.destIndex;
        facts.v[506] = p.salt;
        facts.v[507] = buffers[p.sourceIndex].v.length();
        facts.v[508] = buffers[p.destIndex].v.length();
        facts.v[509] = dynamicOutput.v.length();
        facts.v[510] = uint(buffers[p.sourceIndex].v[0]);
        facts.v[511] = wordInput.v[0];
    }''')
p=root/'drivers/AdrenoMetal/NativeTurnipByteTest.h'
s=p.read_text().replace('VkDescriptorSetLayoutBinding bindings[5]', 'VkDescriptorSetLayoutBinding bindings[6]')
s=s.replace('for (unsigned i = 0; i < 5; ++i)\n            bindings[i]', 'for (unsigned i = 0; i < 6; ++i)\n            bindings[i]')
s=s.replace('dsl.bindingCount = 5;', 'dsl.bindingCount = 6;')
s=s.replace('VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 5}', 'VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 6}')
s=s.replace('VkWriteDescriptorSet writes[5]', 'VkWriteDescriptorSet writes[6]')
s=s.replace('for (unsigned i = 0; i < 5; ++i) {\n            writes[i]', 'for (unsigned i = 0; i < 6; ++i) {\n            writes[i]')
s=s.replace('&infos[i == 0 || i == 4 ? 0 : i + 1]', '&infos[i == 5 ? 1 : i == 0 || i == 4 ? 0 : i + 1]')
s=s.replace('d.vkUpdateDescriptorSets(d.device, 5,', 'd.vkUpdateDescriptorSets(d.device, 6,')
s=s.replace('            expected[1][513] = 0;', '''            uint32_t firstWord = 0;
            memcpy(&firstWord, expected[0], sizeof firstWord);
            const uint32_t facts[] = {0, 1, salt, bytes, bytes, 259, expected[0][0], firstWord};
            memcpy(&expected[1][2016], facts, sizeof facts);
            expected[1][513] = 0;''')
s=s.replace('            if (good != int((round + 1)', '''            for (unsigned i = 0; i < 8; ++i)
                out.byteFacts[i] = reinterpret_cast<volatile uint32_t *>(b[1].words)[504 + i];
            if (good != int((round + 1)''')
p.write_text(s)
p=root/'drivers/AdrenoMetal/NativeTurnipSmoke.h'
replace(p,'    unsigned byteExpected[5] = {}, byteActual[5] = {};','    unsigned byteExpected[5] = {}, byteActual[5] = {};\n    unsigned byteFacts[8] = {};')
p=root/'drivers/AdrenoMetal/NativeAdrenoMetalPlugin.mm'
replace(p,'                nativeMetalFailure(*probe, "BYTE8 qualification", details);', '''                if (used < sizeof details)
                    snprintf(details + used, sizeof details - used,
                             " facts src=%u dst=%u salt=%u len=%u/%u/%u first=%x word=%x",
                             test.byteFacts[0], test.byteFacts[1], test.byteFacts[2], test.byteFacts[3],
                             test.byteFacts[4], test.byteFacts[5], test.byteFacts[6], test.byteFacts[7]);
                nativeMetalFailure(*probe, "BYTE8 qualification", details);''')
replace(p,'// Experimental board opt-in: use the actual R8 descriptor/compiler\n        // route, then qualify it in this process before any Metal device opens.', '// Experimental board opt-in: qualify the emulated byte-storage path\n        // in this process before any Metal device opens.')
p=dev/'board.toml';replace(p,'mrr-r38-metal-byte32','mrr-r39-metal-bounds32')
capture=json.loads((task/'.scratch/mrr-live-20261205-040918/metadata.json').read_text())
result=f'''\n\n## r38 hardware result (2026-12-05)\n\nUSB COM31 recovered; HELLO and six STATUS replies succeeded, USB errors/rejections0.\nCapture `.scratch/mrr-live-20261205-040918`: {capture['bytes']}bytes, SHA256 {capture['sha256']}.\nGPU sub6/6 retired. BYTE8 first round8730/10240 correct (two-round denominator20480), stage9.\nPer-buffer good counts1984/1792/2045/1087/1822. First mismatches: b0[1]30->fe;\nb1[1]1e->a5; b2[0x100]1c->a5; b3[0]a5->7f; b4[0x120]2f->a5.\nA later mediaserverd client failed enumeration (setup4/vk=-3); it does not erase the completed test's failure.\nCoherent4/4 and UEFI24/1/0 remain good. Metal handoff offers0/done0; CPU copies6/6.\nSpringBoard/backboardd are present; watchdogd SIGTRAP persists. Metal acceleration is not qualified.\n'''
for p in [task/'roadmap/r38_metal_byte32.md',dev/'docs/29-r38-metal-byte32.md']:
    s=p.read_text().replace('Status:8 native tests and full image audit passed; awaiting hardware test.','Status: hardware byte qualification failed; see result below.')
    p.write_text(s+result)
r39='''# r39 A650 R32 bounds descriptor\n\nStatus: source candidate, build and hardware verification pending.\n\nr38 completed GPU work but failed8730/10240 first-round bytes. R8 bounds remain\nunqualified on A650; the exact root cause of the input-buffer corruption is not\nyet established. This candidate removes the remaining R8 hardware dependency:\nslot1 uses R32 with one query element per logical byte. It is RESINFO-only;\nall data uses slot0's aligned R32 path and masked atomics. The existing IR3\nsize conversion is cancelled as before. No A7xx instructions or new MRR register\nvalues are introduced. Descriptor arrays and dynamic offset bindings are retained.\n\nThe real test also records push constants, actual source/destination/dynamic array\nlengths, the first byte and its R32 word in an unused32-byte portion of the output.\nThose bytes are checked against the CPU oracle as part of the same20480-byte gate.\nThis change is a hardware candidate, not proof of working Metal compositing.\n'''
(task/'roadmap/r39_metal_bounds32.md').write_text(r39)
(dev/'docs/30-r39-metal-bounds32.md').write_text(r39)
p=dev/'porting.toml';s=p.read_text();anchor='  "r38: '
idx=s.index(anchor)
s=s[:idx]+'  "r39: r38实机BYTE8首轮8730/10240，sub6/6退休但handoff0。去掉尚未实测通过的R8边界格式，slot1改R32查询专用描述符（每个元素代表一个逻辑字节）；保留slot0字对齐读/掩码原子写。真实测试回传参数/数组长度/首字节并纳入20480字节校验。尚未通过构建及硬件；详见 docs/30-r39-metal-bounds32.md。",\n'+s[idx:]
s=s.replace('r38实机仍待验证；','r38实机8730/10240字节匹配，stage9，Metal被拦下；')
p.write_text(s)
for file in ['drivers/AdrenoMetal/README.md','docs/drivers/adreno-metal.md']:
    p=root/file;p.write_text(p.read_text()+'''\n\n## MRR r39 R32-only bounds candidate\n\nr38 retired its GPU work but matched8730/10240 first-round bytes; Metal stayed\nblocked. r39 replaces the query-only R8 descriptor with R32, one element per\nlogical byte, and retains the exact scalar bounds guard and word atomics. The\nqualification output now includes actual push constants and array lengths,\nchecked by the CPU oracle. Hardware qualification remains required.\n''')
p=root/'docs/zh/drivers/adreno-metal.md';p.write_text(p.read_text()+'''\n\n## r39 R32边界候选\n\nr38实机GPU任务退休但首轮仅8730/10240匹配，未接通Metal。r39将查询专用\nR8描述符改为R32，每个查询元素代表一个逻辑字节，数据路径仍为字对齐读/\n掩码原子写。测试回传真实参数和数组长度并与CPU预期一起核验；仍须实机验证。\n''')
for name in ['build-r38-turnip.py','build-r38-userspace.py','build-r38.py','finalize-r38.py','verify-r38-final.py']:
    s=(task/'.scratch'/name).read_text().replace('r38','r39').replace('metal-byte32','metal-bounds32')
    s=s.replace('qualified byte storage','byte bounds candidate')
    (task/'.scratch'/name.replace('r38','r39')).write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r39 source candidate prepared; r38 artifacts preserved',flush=True)

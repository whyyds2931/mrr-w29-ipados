from pathlib import Path
import shutil, json, difflib
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
mesa=(root/'.cache/mesa-work').resolve()
def edit(p,old,new):
    s=p.read_text(); assert s.count(old)==1,(p,old[:80],s.count(old)); p.write_text(s.replace(old,new))
backup=root/'build/adreno-metal-plugin-r36-preserved'
assert not backup.exists()
shutil.copytree(root/'build/adreno-metal-plugin',backup)
shutil.copy2(root/'build/mesa-tu-ios/src/freedreno/vulkan/libvulkan_freedreno.dylib',backup/'r36-turnip.dylib')
patch=[]
for rel in ['src/freedreno/vulkan/tu_device.cc','src/freedreno/vulkan/tu_descriptor_set.cc']:
    p=mesa/rel; before=p.read_text(); after=before
    if rel.endswith('tu_device.cc'):
        old='      device->info = &device->dev_info;'
        new=old+'''
#ifdef TU_HAS_DARWIN
      /* Experimental A650 R32 + typed R8 SSBO descriptors. The Metal frontend
       * opts in only with a board boot argument and must pass real byte shader
       * readback before opening the runtime. No A7xx isam.v/16-bit claim. */
      if (fd_dev_gpu_id(&device->dev_id) == 650 &&
          debug_get_bool_option("TU_A650_STORAGE8_TEST", false))
         device->dev_info.props.storage_8bit = true;
#endif'''
    else:
        old='''   /* Any configuration enabling 8-bit storage support will also provide 16-bit
    * storage support and 16-bit descriptors capable of 32-bit isam loads. This
    * indirectly ensures we won't need more than two descriptors for access of
    * any size.
    */
   assert(!info->props.storage_8bit || (info->props.storage_16bit &&
                                       info->props.has_isam_v));'''
        new='''   /* Two valid byte-storage layouts: A7xx uses R16 (including 32-bit
    * isam.v) + R8; the experimental A650 path uses R32 + R8. Never enable
    * R16 + R32 + R8 here: descriptor-index lowering assumes R8 is slot 1.
    */
   assert(!info->props.storage_8bit || !info->props.storage_16bit ||
          info->props.has_isam_v);'''
    assert after.count(old)==1;after=after.replace(old,new);p.write_text(after)
    patch.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+rel,tofile='b/'+rel))
patchname='patches/mesa/turnip-darwin-a650-storage8-test.patch'
(root/patchname).write_text(''.join(patch))
pins=root/'scripts/data/adreno-compiler-inputs.json'; j=json.loads(pins.read_text());assert patchname not in j['patches'];j['patches'].append(patchname);pins.write_text(json.dumps(j,indent=2)+'\n')
frontend=root/'drivers/AdrenoMetal'
shutil.copy2(task/'r37-byte-test.h',frontend/'NativeTurnipByteTest.h')
shutil.copy2(task/'r37-bytes.comp',frontend/'shaders/smoke_bytes.comp')
smoke=frontend/'NativeTurnipSmoke.h'
edit(smoke,'    bool ok = false;','    int byteVerified = -1, byteStage = 0;\n    bool bytePending = false;\n    bool ok = false;')
edit(smoke,'template <typename Marker>\nstatic Result run(Marker &&mark, const char *libraryPath) {',
     '#include "NativeTurnipByteTest.h"\n\ntemplate <typename Marker>\nstatic Result run(Marker &&mark, const char *libraryPath, bool byteOnly = false) {')
edit(smoke,'    app.apiVersion = VK_API_VERSION_1_1;','    app.apiVersion = byteOnly ? VK_API_VERSION_1_2 : VK_API_VERSION_1_1;')
edit(smoke,'    INSTANCE_FN(vkGetPhysicalDeviceMemoryProperties);','    INSTANCE_FN(vkGetPhysicalDeviceMemoryProperties);\n    INSTANCE_FN(vkGetPhysicalDeviceProperties);')
edit(smoke,'    Device d;\n    r = vkCreateDevice', '''    VkPhysicalDevice8BitStorageFeatures bytesFeature = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_8BIT_STORAGE_FEATURES};
    VkPhysicalDeviceShaderFloat16Int8Features int8Feature = {VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SHADER_FLOAT16_INT8_FEATURES};
    VkPhysicalDeviceFeatures coreFeatures = {};
    if (byteOnly) {
        VkPhysicalDeviceProperties properties = {};
        vkGetPhysicalDeviceProperties(physical, &properties);
        // The test uses a 256-byte dynamic offset; never issue an invalid bind.
        if (!properties.limits.minStorageBufferOffsetAlignment ||
            256 % properties.limits.minStorageBufferOffsetAlignment) return fail(5, -9);
        bytesFeature.storageBuffer8BitAccess = VK_TRUE;
        bytesFeature.pNext = &int8Feature;
        int8Feature.shaderInt8 = VK_TRUE;
        coreFeatures.shaderStorageBufferArrayDynamicIndexing = VK_TRUE;
        dci.pNext = &bytesFeature; dci.pEnabledFeatures = &coreFeatures;
    }
    Device d;
    r = vkCreateDevice''')
edit(smoke,'    // The three tests are independent:', '''    if (byteOnly) {
        out.byteVerified = byteComputeTest(d, mark, out.byteStage, out.bytePending);
        out.ok = !out.byteStage && out.byteVerified == 20480;
        if (!out.bytePending) {
            d.vkDestroyCommandPool(d.device, d.pool, nullptr);
            d.vkDestroyDevice(d.device, nullptr);
            vkDestroyInstance(instance, nullptr);
        }
        return out;
    }

    // The three tests are independent:''')
plugin=frontend/'NativeAdrenoMetalPlugin.mm'
edit(plugin,'        // Turnip chooses each pass\'s rendering:', '''        // Experimental board opt-in: use the actual R8 descriptor/compiler
        // route, then qualify it in this process before any Metal device opens.
        if (bootArgSet("gpu-storage8-test=1")) {
            setenv("TU_A650_STORAGE8_TEST", "1", 1);
            char library[1024] = {};
            Gpu *probe = makeGpu(port);
            if (!probe || !turnip::libraryPath(library, sizeof library)) return nil;
            const auto test = turnip::run([probe](uint32_t m) { probe->mark(m); }, library, true);
            char result[160];
            snprintf(result, sizeof result, "BYTE8 %s bytes=%d/20480 setup=%d vk=%d stage=%d pending=%d",
                     test.ok ? "PASS" : "FAIL", test.byteVerified, test.stage, test.vkResult, test.byteStage, test.bytePending);
            streamText(*probe, result);
            if (!test.ok) {
                nativeMetalFailure(*probe, "BYTE8 qualification", result);
                delete probe;
                return nil;
            }
            delete probe;
        }
        // Turnip chooses each pass's rendering:''')
edit(dev/'board.toml','"sheng-build-tag=mrr-r36-metal-coherent",','"sheng-build-tag=mrr-r37-metal-byte8",\n  "gpu-storage8-test=1",')
edit(dev/'porting.toml','  "r36: A650 Linux', '  "r37: 对照 gts7xlwifi main2 实测记录，参考 Mesa 同为 85fda3b，但转译器为 555b13d；当前 87a869f 强制需要 storageBuffer8BitAccess。增加受 bootarg 控制的 A650 R32+R8 描述符路径，不声明 isam.v 或 16bit；每进程创建 Metal 前真实执行两轮字节着色器、逐字节检查 20480 字节（数组、向量、符号、动态偏移、邻接哨兵）。未通过则不发布 Metal。构建与实机结果待记录。",\n  "r36: A650 Linux')
for name in ['build-r36-userspace.py','build-r36.py','verify-r36-final.py','finalize-r36.py']:
    s=(task/name).read_text().replace('r36','r37').replace('metal-coherent','metal-byte8').replace('A650 cached coherent Metal','A650 qualified byte storage')
    (task/name.replace('r36','r37')).write_text(s)
audit=task/'audit-r34-fixed.py';s=audit.read_text().replace("('mrr-r35-metal-handoff', 'mrr-r36-metal-coherent')", "('mrr-r35-metal-handoff', 'mrr-r36-metal-coherent', 'mrr-r37-metal-byte8')").replace("options.tag == 'mrr-r36-metal-coherent'", "options.tag in ('mrr-r36-metal-coherent', 'mrr-r37-metal-byte8')");audit.write_text(s)
print('r37 experimental source ready; requires build and hardware qualification',flush=True)

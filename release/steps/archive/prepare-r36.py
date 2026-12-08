from pathlib import Path
import shutil

root = Path('/home/whyyds/ipados-research/repos/UniXNU')
dev = root.parent / 'UniXNU-mrr_w29'
def edit(path, old, new):
    text = path.read_text()
    assert text.count(old) == 1, (path, old[:80], text.count(old))
    path.write_text(text.replace(old, new))

# The frontend builder recreates this directory. Preserve the last bootable inputs.
backup = root / 'build/adreno-metal-plugin-r35-preserved'
assert not backup.exists()
shutil.copytree(root / 'build/adreno-metal-plugin', backup)

publish = dev / 'drivers/Adreno650/NativeAdrenoPublish.cpp'
edit(publish, 'struct View {uint32_t token;IOMemoryDescriptor *descriptor;};',
     'struct View {uint32_t token;IOMemoryDescriptor *descriptor;IOOptionBits options;};')
edit(publish, '*memory=v->descriptor;*options=kIOMapAnywhere|kIOMapInhibitCache;',
     '*memory=v->descriptor;*options=v->options;')
edit(publish, 'if(backing && backing->system() && backing->descriptor() && v && !v->descriptor)',
     'if(backing && backing->descriptor() && (backing->system() ||\n'
     '        (native_adreno_owned_coherent && native_adreno_io_coherent && !backing->imported())) && v && !v->descriptor)')
edit(publish, '    IOLockUnlock(g.lock);\n    if(status){native_adreno_view_diag[3]',
     '    if(!status && v)v->options=*options; // Repeated maps must preserve the original CPU cache attribute.\n'
     '    IOLockUnlock(g.lock);\n    if(status){native_adreno_view_diag[3]')
edit(publish, 'extern "C" volatile uint32_t native_adreno_table_switches[8];',
     'extern "C" volatile uint32_t native_adreno_table_switches[8];\n'
     'extern "C" volatile uint32_t native_adreno_owned_coherent,native_adreno_io_coherent;\n'
     'extern "C" volatile uint32_t native_adreno_mount_fail[4],native_mrr_gpu_coherent[6];')
edit(publish, '    const uint32_t n=d.marks_total;',
     '    snprintf(line,sizeof line,"MRR GPU_COHERENT state=%u rounds=%u/%u view=%x/%x flags=%u/%u",\n'
     '             native_mrr_gpu_coherent[0],native_mrr_gpu_coherent[1],native_mrr_gpu_coherent[2],\n'
     '             native_mrr_gpu_coherent[3],native_mrr_gpu_coherent[4],native_adreno_io_coherent,native_adreno_owned_coherent);\n'
     '    boot_diag_emit(line);\n'
     '    snprintf(line,sizeof line,"MRR GPU_VM mount=%u/%x/%x count=%u created=%u destroyed=%u live=%u switch=%x/%x",\n'
     '             native_adreno_mount_fail[0],native_adreno_mount_fail[1],native_adreno_mount_fail[2],native_adreno_mount_fail[3],\n'
     '             native_adreno_table_switches[2],native_adreno_table_switches[3],native_adreno_table_switches[4],\n'
     '             native_adreno_table_switches[6],native_adreno_table_switches[7]);\n'
     '    boot_diag_emit(line);\n'
     '    const uint32_t n=d.marks_total;')

probe = dev / 'package/GpuProbe.cpp'
edit(probe, 'uint32_t native_gpu_publish[16];',
     'volatile uint32_t native_mrr_gpu_coherent[6]; // state, rounds, first/repeated CPU view options\n'
     'extern volatile uint32_t native_adreno_io_coherent,native_adreno_owned_coherent;\n'
     'uint32_t native_gpu_publish[16];')
edit(probe, '                maps[i] = desc[i]->createMappingInTask(kernel_task, 0, opt[i]);',
     '                if(native_mrr_gpu_coherent[0]==1) {\n'
     '                    IOMemoryDescriptor *again=nullptr;IOOptionBits repeated=0;\n'
     '                    const IOReturn rs=uc->clientMemoryForType(tokens[i],&repeated,&again);\n'
     '                    native_mrr_gpu_coherent[3]=uint32_t(opt[i]);native_mrr_gpu_coherent[4]=uint32_t(repeated);\n'
     '                    const bool same=!rs && again==desc[i] && repeated==opt[i] && opt[i]==kIOMapAnywhere;\n'
     '                    if(again)again->release();\n'
     '                    if(!step(same?kIOReturnSuccess:kIOReturnError)) {mapped=false;continue;}\n'
     '                }\n'
     '                maps[i] = desc[i]->createMappingInTask(kernel_task, 0, opt[i]);')
anchor = '// Mode 12: the staged AGXAccelerator'
text = probe.read_text(); assert text.count(anchor)==1
function = '''// MRR Linux a6xx_catalog.c: A650 0x06050002 has HAS_CACHED_COHERENT;
// sm8250.dtsi gpu SMMU is dma-coherent; msm_gem.c maps these BOs IOMMU_CACHE.
// Prove the XNU mapping before advertising Metal: dirty CPU command/target lines,
// GPU reads the IB and writes the target, CPU reads it without flush/invalidate.
// The existing ucRound checks a repeated view too. No userspace accelerator yet.
bool coherentSelfTest() {
    IOService *svc=native_adreno_published_service();
    if(!svc)return false;
    native_mrr_gpu_coherent[0]=1;
    native_adreno_io_coherent=1;native_adreno_owned_coherent=1;
    const uint32_t errors=native_gpu_publish[4]-native_gpu_publish[3];
    native_mrr_gpu_coherent[1]=uint32_t(ucRound(svc));
    if(native_mrr_gpu_coherent[1]==4)
        native_mrr_gpu_coherent[2]=uint32_t(ucRound(svc));
    const bool ok=native_mrr_gpu_coherent[1]==4 && native_mrr_gpu_coherent[2]==4 &&
        errors==native_gpu_publish[4]-native_gpu_publish[3];
    native_mrr_gpu_coherent[0]=ok?2:3;
    if(!ok) {native_adreno_io_coherent=0;native_adreno_owned_coherent=0;}
    publishRow(ok?"cached coherent ok":"cached coherent failed");
    return ok;
}

'''
probe.write_text(text.replace(anchor,function+anchor))
edit(probe,'if (selfTest() && gMode >= 12) metal();','if (selfTest() && gMode >= 12 && coherentSelfTest()) metal();')
edit(dev/'board.toml','mrr-r35-metal-handoff','mrr-r36-metal-coherent')

# Keep the complete bounded refusal in persistent telemetry rows, not a 40-byte prefix.
header = root/'drivers/AdrenoMetal/NativeMetalFailure.h'
header.write_text('''// SPDX-License-Identifier: MIT
#pragma once
#include <cstdio>
#include <cstring>
// Reserved rows 24..47 hold a startup refusal until live telemetry replaces them.
// Same marker ABI as streamTelemetry; no connection and no sleeping needed.
template<class Gpu> static void nativeMetalFailure(Gpu &gpu, const char *step, const char *reason) {
    if(!reason || !reason[0])reason="no error detail";
    const size_t bytes=strlen(reason), shown=bytes<1760?bytes:1760;
    for(unsigned row=0;row<24;++row) {
        char line[96]={};
        if(row==0)snprintf(line,sizeof line,"FAIL %.40s bytes=%zu%s",step,bytes,bytes>shown?" truncated":"");
        else if(size_t(row-1)*80<shown)
            snprintf(line,sizeof line,"%02u %.80s",row,reason+(row-1)*80);
        gpu.mark(0xC000u|unsigned(24+row));
        const size_t length=strlen(line);
        for(size_t i=0;i<length;i+=2) {
            const unsigned a=(unsigned char)line[i]&0x7f,b=i+1<length?((unsigned char)line[i+1]&0x7f):0;
            gpu.mark(0x8000u|(a<<7)|b);
        }
    }
}
''')
plugin=root/'drivers/AdrenoMetal/NativeAdrenoMetalPlugin.mm'
edit(plugin,'#include "ExceptionDiag.h"','#include "ExceptionDiag.h"\n#include "NativeMetalFailure.h"')
edit(plugin,'        // The row holds 63 characters:',
     '        nativeMetalFailure(*gpu, step, detail);\n        // The row holds 63 characters:')
edit(plugin,'            gpu->mark(0x68f2);','            gpu->mark(0x68f2);\n            nativeMetalFailure(*gpu, "PUB device", nmb_last_error());')

note='''\n## MRR A650 cached memory contract\n\nThe MRR port verifies cached CPU views and GPU write-back inner-shareable mappings\nbefore reporting OwnedCoherent to Turnip. Repeated CPU mappings retain their\noriginal cache options. Metal startup failures retain up to 1760 characters in\ntelemetry rows 24–47, including an explicit truncation marker for longer reasons.\nThis is not evidence of working system composition; GPU completion and scanout\ncompletion must be observed on the device.\n'''
for path in [root/'drivers/AdrenoMetal/README.md',root/'docs/drivers/adreno-metal.md',dev/'drivers/Adreno650/README.md']:
    with path.open('a') as out:out.write(note)
for path in root.glob('docs/**/adreno-metal*.md'):
    if path!=root/'docs/drivers/adreno-metal.md' and ('zh' in str(path)):
        with path.open('a') as out:out.write('\nMRR A650 在发布缓存一致性能力前验证 CPU/GPU 双向可见性；复用映射保留缓存属性。启动失败详情分段保留，不再只显示前 40 字符。系统合成仍需实机完成帧验证。\n')
port=dev/'porting.toml'; text=port.read_text(); at=text.index('r35 USB') if 'r35 USB' in text else text.index('r35')
start=text.rfind('findings = [',0,at)
assert start>=0
text=text[:start]+text[start:].replace('findings = [','findings = [\n  "r36: A650 Linux 条目有 HAS_CACHED_COHERENT，GPU SMMU dma-coherent；当前 XNU 两个能力变量均为 0，必然缺少 Metal floor 的 cached coherent memory。修正重复 CPU 映射的缓存属性，发布 Metal 前通过两轮缓存一致性验证再启用；保留完整设备创建错误与 VM 拒绝状态。未实机确认系统合成。",',1)
port.write_text(text)
print('r36 source changes prepared; r35 userspace inputs preserved',flush=True)

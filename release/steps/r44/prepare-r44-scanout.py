"""Optimize the matched r42 userspace, preserving r42/r43 images and source overlays."""
from pathlib import Path
import hashlib, json, re, shutil

root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
src=root/'drivers/AdrenoMetal'
backup=task/'r44-before'
backup.mkdir(exist_ok=True)
def edit(rel, fn):
    p=root/rel
    old=p.read_text()
    b=backup/rel
    assert not b.exists(), 'already prepared: '+rel
    b.parent.mkdir(parents=True,exist_ok=True)
    b.write_text(old)
    p.write_text(fn(old))

# Same AIR entry/interface as the working scalar kernel. One invocation copies
# four adjacent pixels, preserving the mandatory opaque alpha. Only aligned,
# multiple-of-four rows select it; every other layout retains the scalar path.
original=(src/'shaders/scanout_convert.ll').read_text()
start=original.index('define void @scanout_opaque(')
end=original.index('\n}',start)+2
body=original[start:end].replace('@scanout_opaque(', '@scanout_opaque4(')
body=body.replace('  %x64 = zext i32 %x to i64','  %pixel = shl i32 %x, 2\n  %x64 = zext i32 %pixel to i64')
body=body.replace('%v = load i32, ptr addrspace(1) %sp, align 4','%v = load <4 x i32>, ptr addrspace(1) %sp, align 16')
body=body.replace('%px = or i32 %v, -16777216','%px = or <4 x i32> %v, <i32 -16777216, i32 -16777216, i32 -16777216, i32 -16777216>')
body=body.replace('store i32 %px, ptr addrspace(1) %dp, align 4','store <4 x i32> %px, ptr addrspace(1) %dp, align 16')
head=original[:original.index('define void')]
tail=original[original.index('attributes #0'):]
tail=tail.replace('!air.kernel = !{!9, !22, !26}', '!air.kernel = !{!22}')
tail=tail.replace('!9 = !{ptr @scanout_convert, !10, !11}','!9 = !{}').replace('!26 = !{ptr @scanout_xr, !10, !11}','!26 = !{}').replace('ptr @scanout_opaque,','ptr @scanout_opaque4,')
(src/'shaders/scanout_opaque4.ll').write_text('; MRR r44: width parameter counts four-pixel vectors; strides remain uint words.\n'+head+body+'\n\n'+tail)

generator='''# SPDX-License-Identifier: MIT
"""Assemble the optimized scanout AIR without rebuilding the unchanged Rust runtime."""
from pathlib import Path
import subprocess, shutil
root=Path(__file__).resolve().parents[1]
source=root/'drivers/AdrenoMetal/shaders/scanout_opaque4.ll'
out=root/'build/turnip-smoke'
out.mkdir(parents=True,exist_ok=True)
air=out/'scanout_opaque4.air'
subprocess.run([shutil.which('llvm-as') or '/usr/lib/llvm-21/bin/llvm-as',str(source),'-o',str(air)],check=True)
data=air.read_bytes()
text='#pragma once\\nstatic const unsigned char kScanoutOpaque4Air[] = {\\n'
text+='\\n'.join(','.join('0x%02x'%b for b in data[i:i+16])+',' for i in range(0,len(data),16))
text+='\\n};\\n'
(out/'ScanoutOpaque4Air.h').write_text(text)
'''
(root/'scripts/gen-scanout-opaque4.py').write_text(generator)
edit('scripts/build-adreno-metal-plugin.py',lambda s:s.replace("pm4 = OUT / 'AdrenoPM4.o'", "subprocess.run([sys.executable, ROOT / 'scripts/gen-scanout-opaque4.py'], check=True)\npm4 = OUT / 'AdrenoPM4.o'"))

def presenter(s):
    s=s.replace('#include <atomic>','#include <atomic>\n#include "ScanoutOpaque4Air.h"')
    s=s.replace('    bool ready() const {', '    uint32_t vectorFrames=0, vectorCheck=0; // check: 1 pass, 2 unavailable, 3 mismatch\n    bool ready() const {')
    a='''            const uint32_t params[4] = {frame.width, rows, (uint32_t)(frame.stride / 4), (uint32_t)(scanout_.stride / 4)};
            [encoder setComputePipelineState:opaque_];'''
    b='''            const bool vector = !(frame.width & 3) && !(frame.stride & 15) && !(scanout_.stride & 15) && qualifyVector();
            const uint32_t threads = vector ? frame.width / 4 : frame.width;
            const uint32_t params[4] = {threads, rows, (uint32_t)(frame.stride / 4), (uint32_t)(scanout_.stride / 4)};
            [encoder setComputePipelineState:vector ? opaque4_ : opaque_];'''
    assert a in s
    s=s.replace(a,b,1)
    s=s.replace('MTLSizeMake((frame.width + 15) / 16, (rows + 7) / 8, 1)', 'MTLSizeMake((threads + 15) / 16, (rows + 7) / 8, 1)',1)
    s=s.replace('''            [commands waitUntilCompleted];
            return commands.status''','''            [commands waitUntilCompleted];
            if (vector && commands.status == MTLCommandBufferStatusCompleted) ++vectorFrames;
            return commands.status''',1)
    marker='    // A half-float frame: one thread per pixel'
    test='''    // Before selecting vector loads, execute this exact shader on this runtime/GPU.
    // Odd group boundaries, unequal padded strides, random alpha, and untouched
    // row/allocation guards are all read back. A failure keeps the scalar path.
    bool qualifyVector() {
        if (vectorCheck) return vectorCheck == 1;
        vectorCheck = 2;
        if (!native_bridge_metal_library_with_air) return false;
        id<MTLLibrary> lib = native_bridge_metal_library_with_air(kScanoutOpaque4Air, sizeof kScanoutOpaque4Air);
        id<MTLFunction> fn = [lib newFunctionWithName:@"scanout_opaque4"];
        NSError *error=nil;
        opaque4_ = fn ? [device_ newComputePipelineStateWithFunction:fn error:&error] : nil;
        if (!opaque4_ || opaque4_.maxTotalThreadsPerThreadgroup < 128) return false;
        id<MTLBuffer> input=[device_ newBufferWithLength:4096 options:MTLResourceStorageModeShared];
        id<MTLBuffer> output=[device_ newBufferWithLength:4096 options:MTLResourceStorageModeShared];
        if (!input || !output) return false;
        uint32_t *a=(uint32_t *)input.contents, *b=(uint32_t *)output.contents;
        for (unsigned i=0;i<1024;++i) {a[i]=i*2654435761u; b[i]=0x5a5a5a5a;}
        const uint32_t p[4]={17,9,80,84}; // 68 pixels, guard invocations at x >= 17 / y >= 9
        id<MTLCommandBuffer> cmd=[queue_ commandBuffer];
        id<MTLComputeCommandEncoder> e=[cmd computeCommandEncoder];
        if (!e) return false;
        [e setComputePipelineState:opaque4_];
        [e setBuffer:input offset:0 atIndex:0]; [e setBuffer:output offset:0 atIndex:1];
        [e setBytes:p length:sizeof p atIndex:3];
        [e dispatchThreadgroups:MTLSizeMake(2,2,1) threadsPerThreadgroup:MTLSizeMake(16,8,1)];
        [e endEncoding]; [cmd commit]; [cmd waitUntilCompleted];
        if (cmd.status != MTLCommandBufferStatusCompleted) return false;
        for (unsigned i=0;i<1024;++i) {
            const unsigned y=i/84,x=i%84;
            const uint32_t want=y<9 && x<68 ? a[y*80+x]|0xff000000u : 0x5a5a5a5a;
            if (b[i]!=want) {vectorCheck=3; return false;}
        }
        vectorCheck=1; return true;
    }
'''
    assert marker in s
    s=s.replace(marker,test+marker)
    s=s.replace('convert_ = nil, opaque_ = nil, xr_ = nil','convert_ = nil, opaque_ = nil, opaque4_ = nil, xr_ = nil')
    return s
edit('drivers/AdrenoMetal/GpuScanoutPresenter.h',presenter)

def client(s):
    s=s.replace('    uint64_t totalMs;', '    uint32_t waitMs, vectorFrames, vectorCheck;\n    uint64_t totalMs;')
    s=s.replace('        const uint64_t began = mach_absolute_time();','        stats_->waitMs = (uint32_t)(clock_gettime_nsec_np(CLOCK_UPTIME_RAW)/1000-offeredUs)/1000;\n        const uint64_t began = mach_absolute_time();')
    s=s.replace('        stats_->lastResult = (int)r;', '        stats_->vectorFrames=presenter_->vectorFrames; stats_->vectorCheck=presenter_->vectorCheck;\n        stats_->lastResult = (int)r;')
    s=s.replace('if (a[x] != b[x])', 'if (a[x] != (b[x] | 0xff000000u))')
    return s
edit('drivers/AdrenoMetal/GpuScanoutClient.h',client)

def phase(s):
    old='"PF %llu/%llu r%d v%llu/%llu t%u a%llu"'
    new='"P44 %llu/%llu r%d v%llu/%llu t%u a%llu w%u q%u x%u"'
    assert old in s
    s=s.replace(old,new).replace('(unsigned long long)(served ? st.totalMs / served : 0));','(unsigned long long)(served ? st.totalMs / served : 0), st.waitMs, st.vectorCheck, st.vectorFrames);')
    return s
edit('drivers/AdrenoMetal/NativeMetalBridgePhase.h',phase)
files=['GpuScanoutPresenter.h','GpuScanoutClient.h','NativeMetalBridgePhase.h','shaders/scanout_opaque4.ll']
(task/'r44-source-hashes.json').write_text(json.dumps({f:hashlib.sha256((src/f).read_bytes()).hexdigest() for f in files},indent=2)+'\n')
print('r44 source prepared; hardware qualification and performance remain required')

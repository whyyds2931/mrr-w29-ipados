"""Keep real GPU qualification and MRR failure reporting in the reference stack."""
from pathlib import Path
import shutil
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
active=Path('/home/whyyds/ipados-research/repos/UniXNU')
plugin=root/'drivers/AdrenoMetal'
shutil.copyfile(active/'drivers/AdrenoMetal/NativeMetalFailure.h',plugin/'NativeMetalFailure.h')
path=plugin/'NativeAdrenoMetalPlugin.mm'
s=path.read_text()
assert 'REF42 qualification' not in s
s=s.replace('#include "ExceptionDiag.h"','#include "ExceptionDiag.h"\n#include "NativeMetalFailure.h"')
needle='        if (!nativeIsRenderServer()) return device = clientDevice(port);'
# Run on every publishing process before either the render-server or client opens.
anchor='        // Turnip chooses each pass\'s rendering:'
gate='''        // MRR reference-stack qualification: a completed fence alone does not
        // prove shader execution. Keep all original fill/compute/pixel checks.
        {
            char library[1024] = {};
            Gpu *probe = makeGpu(port);
            if (!probe || !turnip::libraryPath(library, sizeof library)) {delete probe; return nil;}
            const auto test = turnip::run([probe](uint32_t m) {probe->mark(m);}, library);
            char result[256];
            snprintf(result, sizeof result, "REF42 %s fill=%d c=%d tri=%d bad=%d",
                     test.ok ? "PASS" : "FAIL", test.verified, test.computeWords,
                     test.renderTriangle, test.renderOther);
            streamText(*probe, result);
            if (!test.ok) {
                const size_t used = strlen(result);
                snprintf(result + used, sizeof result - used,
                         " setup=%d vk=%d compute=%d render=%d pending=%d error=%.95s",
                         test.stage, test.vkResult, test.computeStage, test.renderStage,
                         test.pending, turnip::gFirstError);
                nativeMetalFailure(*probe, "REF42 qualification", result);
                delete probe;
                return nil;
            }
            delete probe;
        }
'''
assert s.count(anchor)==1
s=s.replace(anchor,gate+anchor)
# Preserve the detailed kernel row reporting from MRR without changing runtime behavior.
s=s.replace('        streamText(*gpu, text);\n        // A refusal', '        streamText(*gpu, text);\n        nativeMetalFailure(*gpu, step, detail);\n        // A refusal',1)
s=s.replace('            gpu->mark(0x68f2);\n            char text[64];', '            gpu->mark(0x68f2);\n            nativeMetalFailure(*gpu, "REF42 runtime", nmb_last_error());\n            char text[64];',1)
path.write_text(s)

path=plugin/'NativeTurnipSmoke.h'
s=path.read_text()
s=s.replace('    bool ok = false;', '    bool pending = false;\n    bool ok = false;',1)
s=s.replace('    VkDevice device = nullptr;', '    bool pending = false; // unresolved submission: retain resources until process exit\n    VkDevice device = nullptr;',1)
s=s.replace('        if (r == VK_SUCCESS) r = vkWaitForFences(device, 1, &fence, VK_TRUE, 5000000000ull);\n        vkDestroyFence(device, fence, nullptr);', '''        if (r == VK_SUCCESS) {
            r = vkWaitForFences(device, 1, &fence, VK_TRUE, 5000000000ull);
            pending = r != VK_SUCCESS;
        }
        if (!pending) vkDestroyFence(device, fence, nullptr);''',1)
s=s.replace('    void destroy(Device &d) {','    void destroy(Device &d) {\n        if (d.pending) return;',1)
s=s.replace('    } while (false);\n    if (pipeline)', '    } while (false);\n    if (d.pending) return result;\n    if (pipeline)',1)
s=s.replace('    } while (false);\n    if (pipeline)', '    } while (false);\n    if (d.pending) return;\n    if (pipeline)',1)
s=s.replace('    d.vkDeviceWaitIdle(d.device);','    out.pending = d.pending;\n    if (d.pending) return out; // no unbounded wait or freeing in-flight resources',1)
path.write_text(s)
path=plugin/'SharedShaderCache.h'
s=path.read_text().replace('org.unixnu.metal.t970','org.unixnu.metal.mrr.r42')
path.write_text(s)
print('REF42 retains strict fill/compute/render qualification, pending-submit lifetime, and MRR detailed failures',flush=True)

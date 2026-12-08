"""Exercise the actual smoke Device/HostBuffer code with a controllable Vulkan queue."""
from pathlib import Path
import subprocess
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
out=root/'build/r42-pending-test'
out.mkdir(exist_ok=True)
s=(root/'drivers/AdrenoMetal/NativeTurnipSmoke.h').read_text()
actual=s[s.index('#define TURNIP_DEVICE_FNS'):s.index('static VkShaderModule shaderModule')]
test=r'''
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <cassert>
#include <cstdint>
#include <cstdio>
ACTUAL_CLASSES
static VkResult submission, completion;
static unsigned waits, fences, unmaps, buffers, memories;
static VkResult VKAPI_CALL createFence(VkDevice,const VkFenceCreateInfo*,const VkAllocationCallbacks*,VkFence* f) { *f=(VkFence)1; return VK_SUCCESS; }
static VkResult VKAPI_CALL submit(VkQueue,uint32_t,const VkSubmitInfo*,VkFence) {return submission;}
static VkResult VKAPI_CALL waitFence(VkDevice,uint32_t,const VkFence*,VkBool32,uint64_t timeout) {assert(timeout==5000000000ull); ++waits; return completion;}
static void VKAPI_CALL destroyFence(VkDevice,VkFence,const VkAllocationCallbacks*) {++fences;}
static void VKAPI_CALL unmap(VkDevice,VkDeviceMemory) {++unmaps;}
static void VKAPI_CALL destroyBuffer(VkDevice,VkBuffer,const VkAllocationCallbacks*) {++buffers;}
static void VKAPI_CALL freeMemory(VkDevice,VkDeviceMemory,const VkAllocationCallbacks*) {++memories;}
int main() {
    for (unsigned scenario=0;scenario<4;++scenario) {
        waits=fences=unmaps=buffers=memories=0;
        submission=scenario==3?VK_ERROR_OUT_OF_HOST_MEMORY:VK_SUCCESS;
        completion=scenario==1?VK_TIMEOUT:scenario==2?VK_ERROR_DEVICE_LOST:VK_SUCCESS;
        Device d;
        d.vkCreateFence=createFence; d.vkQueueSubmit=submit; d.vkWaitForFences=waitFence;
        d.vkDestroyFence=destroyFence; d.vkUnmapMemory=unmap;
        d.vkDestroyBuffer=destroyBuffer; d.vkFreeMemory=freeMemory;
        HostBuffer b; uint32_t word=0;
        b.words=&word; b.buffer=(VkBuffer)1; b.memory=(VkDeviceMemory)1;
        const VkResult result=d.submitAndWait();
        const bool unresolved=scenario==1||scenario==2;
        assert(d.pending==unresolved);
        assert(result==(scenario==3?submission:completion));
        assert(waits==(scenario==3?0u:1u));
        b.destroy(d);
        assert(fences==unsigned(!unresolved));
        assert(unmaps==unsigned(!unresolved));
        assert(buffers==unsigned(!unresolved));
        assert(memories==unsigned(!unresolved));
        assert((b.words!=nullptr)==unresolved);
    }
    puts("PASS: completed, timeout, device-lost and rejected-submit resource lifetimes (4/4)");
}
'''.replace('ACTUAL_CLASSES',actual)
(out/'test.cpp').write_text(test)
subprocess.run(['g++','-std=c++17','-O2','-I',str(root/'.cache/mesa-work/include'),str(out/'test.cpp'),'-o',str(out/'test')],check=True)
subprocess.run([str(out/'test')],check=True)

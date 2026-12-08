"""Compile the candidate with the exact r42 translator, then validate its SPIR-V."""
from pathlib import Path
import subprocess, os, json
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
runtime=root/'.cache/gpu-reference/metal2vulkan'
test=root/'build/r44-translate-test'
(test/'src').mkdir(parents=True,exist_ok=True)
(test/'Cargo.toml').write_text('[package]\nname="mrr-scanout-check"\nversion="0.1.0"\nedition="2021"\n[workspace]\n[dependencies]\nmetal2vulkan={path='+json.dumps(str(runtime/'crates/metal2vulkan'))+'}\n')
(test/'src/main.rs').write_text(r'''
use metal2vulkan::{Budget,device::{Device,DeviceDescription,DevicePolicy},library::Library,pipeline::{FunctionDescriptor,ComputePipelineDescriptor,StageSource}};
fn main() -> Result<(),Box<dyn std::error::Error>> {
 let a:Vec<String>=std::env::args().collect();
 let desc=DeviceDescription::from_khronos_json(&std::fs::read_to_string(&a[1])?,None)?;
 let d=Device::new(desc,DevicePolicy::default())?;
 let l=Library::from_air(&std::fs::read(&a[2])?)?;
 let f=FunctionDescriptor::new(l.function("scanout_opaque4")?);
 let p=d.compile_compute_pipeline(&ComputePipelineDescriptor::new(StageSource::Function(f)),&Budget::standard())?;
 let bytes:Vec<u8>=p.stage.spirv.iter().flat_map(|w|w.to_le_bytes()).collect();
 std::fs::write(&a[3],bytes)?;
 println!("PASS matched translator: {} SPIR-V words, entry {:?}",p.stage.spirv.len(),p.stage.entry_point);
 Ok(())
}
''')
env=os.environ.copy()
env['PATH']='/home/whyyds/.cargo/bin:/root/.cargo/bin:/usr/bin:/bin'
env['CARGO_NET_OFFLINE']='true'
env['CARGO_TARGET_DIR']=str(test/'target')
profile=runtime/'crates/metal2vulkan-validation/profiles/vk12-floor.json'
air=root/'build/turnip-smoke/scanout_opaque4.air'
spv=test/'scanout_opaque4.spv'
subprocess.run(['cargo','run','--manifest-path',str(test/'Cargo.toml'),'--',str(profile),str(air),str(spv)],env=env,check=True)
subprocess.run(['/usr/bin/spirv-val','--target-env','vulkan1.2','--uniform-buffer-standard-layout',str(spv)],check=True)
print('PASS SPIR-V validator (Vulkan 1.2 + uniformBufferStandardLayout enabled by profile)')

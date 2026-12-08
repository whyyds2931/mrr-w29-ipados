"""Package only the new userspace addon and its trust; preserve r43 board/kernel/EFI."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile,tomllib
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
outdir=Path('/mnt/h/matepad-linux/out/ipados-r1')
source=outdir/'payload-mrr-w29-a650-metal-reference-r43-pace.img'
out=outdir/'payload-mrr-w29-a650-metal-r44-scanout.img'
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(source.read_bytes())=='b028c3578a7634a29e77c6d142e6cbc615d4291420f093357f73b5244a778911'
assert not out.exists(),'Preserve existing image: '+str(out)
record=json.loads(source.with_suffix('.payload.json').read_text())
oldargs=record['kernel_args']
assert oldargs.count('sheng-build-tag=mrr-r43-pace')==1
record['kernel_args']=oldargs.replace('sheng-build-tag=mrr-r43-pace','sheng-build-tag=mrr-r44-scanout')
plugin=root/'build/adreno-metal-plugin'
addon=plugin/'mrr-r44-metal.gpuaddon'
trust=plugin/'owner-trust.bundle'
record['gpu_addon_sha256']=sha(addon.read_bytes())
record['trust_cache_sha256']=sha(trust.read_bytes())
paths=['drivers/AdrenoMetal/GpuScanoutPresenter.h','drivers/AdrenoMetal/GpuScanoutClient.h','drivers/AdrenoMetal/NativeMetalBridgePhase.h','drivers/AdrenoMetal/shaders/scanout_opaque4.ll','scripts/gen-scanout-opaque4.py','scripts/build-adreno-metal-plugin.py']
record['r44_sources']={p:sha((root/p).read_bytes()) for p in paths}
record['r44_air_sha256']=sha((root/'build/turnip-smoke/scanout_opaque4.air').read_bytes())
record['r44_preserved_source_image']=str(source)
overlay=task/'r44-source-overlays'
for p in paths:
    dest=overlay/p
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(root/p,dest)
(overlay/'sha256.json').write_text(json.dumps(record['r44_sources'],indent=2)+'\n')
shutil.copyfile(source,out)
for name,path in [('Payloads/kernel.macho.gpuaddon',addon),('Payloads/kernel.macho.trustcache',trust)]:
    subprocess.run(['mcopy','-o','-i',str(out),str(path),'::/EFI/UNIXNU/'+name],check=True)
config=subprocess.check_output(['mtype','-i',str(out),'::/EFI/UNIXNU/unixnu.toml']).decode()
parsed=tomllib.loads(config)
assert parsed['entry'][0]['args']==oldargs
config=config.replace(oldargs,record['kernel_args'],1)
config=config.replace('title = '+json.dumps(parsed['entry'][0]['title']),'title = "mrr-w29 r44: qualified vector GPU scanout"',1)
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/'unixnu.toml';path.write_text(config)
    subprocess.run(['mcopy','-o','-i',str(out),str(path),'::/EFI/UNIXNU/unixnu.toml'],check=True)
record['payload_sha256']=sha(out.read_bytes())
out.with_suffix('.payload.json').write_text(json.dumps(record,indent=2)+'\n')
# Keep all r42 reference-stack checks, including code-page hashes and runtime pins.
audit=(task/'audit-r42-reference.py').read_text()
audit=audit.replace("if options.tag == 'mrr-r42-reference':","if options.tag in ('mrr-r42-reference', 'mrr-r43-pace', 'mrr-r44-scanout'):")
audit=audit.replace("'mrr-r42-reference'):","'mrr-r42-reference', 'mrr-r43-pace', 'mrr-r44-scanout'):")
marker="            assert b'BYTE8 qualification' not in data"
audit=audit.replace(marker,marker+'''
            if options.tag == 'mrr-r44-scanout':
                assert b'P44 %llu/%llu' in data and b'scanout_opaque4' in data
                air=(ROOT/'build/turnip-smoke/scanout_opaque4.air').read_bytes()
                assert air in data, 'optimized AIR not embedded in final plugin'
                assert sha(air)==record['r44_air_sha256']
''')
(task/'audit-r44-scanout.py').write_text(audit)
subprocess.run([sys.executable,str(task/'audit-r44-scanout.py'),'--image',str(out),'--record',str(out.with_suffix('.payload.json')),'--report',str(out)+'.verified.json','--tag','mrr-r44-scanout'],check=True)
print('READY FOR PRELOAD VALIDATION:',out,record['payload_sha256'])

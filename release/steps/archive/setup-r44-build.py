from pathlib import Path
p=Path('/home/whyyds/ipados-research/reference-r42/UniXNU/drivers/AdrenoMetal/GpuScanoutPresenter.h')
s=p.read_text()
line='            const bool vector = !(frame.width & 3) && !(frame.stride & 15) && !(scanout_.stride & 15) && qualifyVector();\n'
s=s.replace(line,'')
s=s.replace('            id<MTLCommandBuffer> commands = [queue_ commandBuffer];',line+'            id<MTLCommandBuffer> commands = [queue_ commandBuffer];',1)
p.write_text(s)
p=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
s=(p/'build-r42-userspace.py').read_text().replace('mrr-r42-metal.gpuaddon','mrr-r44-metal.gpuaddon').replace('r42-{mode}-build.log','r44-{mode}-build.log')
(p/'build-r44-userspace.py').write_text(s)

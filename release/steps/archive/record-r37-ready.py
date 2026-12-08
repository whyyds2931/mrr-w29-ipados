from pathlib import Path
import json,hashlib,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
image=Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-metal-byte8-r37.img')
report=json.loads(Path(str(image)+'.verified.json').read_text())
assert report['sha256']==hashlib.sha256(image.read_bytes()).hexdigest()
assert report['hardware_acceleration_verified'] is False
text=f'''

## Build and final image verification

- iOS Turnip build: passed, full recorded Mesa patch reverse-check passed.
- Smoke shaders including byte test: compiled and spirv-val passed.
- iOS Metal frontend: compiled and real 4 KiB code-signature pages verified.
- Unchanged Rust bridge reused only after identity checks; no translator edits.
- Kernel hash: {report['kernel_source_sha256']} (identical to r36).
- Exact IOAcceleratorES 168-entry ABI check passed against the final kernel.
- Final FAT/EFI, menu (10 seconds/r33 keys), ADT, argument limit, addon and
  trust/signature readback passed. Both final binaries contain the experiment
  markers; final plugin contains the exact validated byte-test SPIR-V.
- Image: H:\\matepad-linux\\out\\ipados-r1\\{image.name}
- Image bytes: {report['bytes']}; SHA256: {report['sha256']}
- Boot arguments: {report['args_bytes']} bytes; with runtime maximum:
  {report['args_with_runtime_max']} < 1000.
- Actual A650 byte execution and Metal system scanout: **not yet tested**.
  Ready to flash preload only after device enters fastboot.

The test also compares R8 reads against R32 reads of the same bytes and reads
signed/vector byte values before writing. Cache UUID includes storage8 mode.
'''
for p in [task/'roadmap/r37_metal_byte8.md',dev/'docs/28-r37-metal-byte8.md']:
    s=p.read_text().replace('Status: source implemented; build and hardware qualification pending.','Status: complete candidate built and audited; awaiting hardware qualification.')
    p.write_text(s+text)
p=task/'roadmap/phase_1_progress.md';s=p.read_text();start=s.index('- 最新进度');end=s.index('\n',start)
s=s[:start]+'- 最新进度（2026-12-05）：见 [r37 A650 字节存储候选版](r37_metal_byte8.md)。参考 gts7xlwifi 实测记录，新增 R32+R8 描述符与启动前两轮 GPU 字节读写资格测试；Mesa、前端、内核及最终镜像校验通过，待刷 preload 实测。r36 已证实缓存一致性修复有效，尚未完成 Metal 系统合成。以下保留阶段1历史判据。'+s[end:];p.write_text(s)
p=dev/'porting.toml';s=p.read_text().replace('构建与实机结果待记录。','iOS Mesa、前端、内核、最终208MiB镜像及168项ABI/签名/EFI回读均已通过；尚未刷入，真实字节执行和Metal合成待验证。详见 docs/28-r37-metal-byte8.md。');p.write_text(s)
s=(task/'.scratch/flash-r36.py').read_text().replace('r36','r37').replace('metal-coherent','metal-byte8').replace('d4d93aedf6e916911e37dcfa96e22c2d7545f331a4021209964fcd7b081a3613',report['sha256'])
(task/'.scratch/flash-r37.py').write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r37 ready:',report['sha256'],flush=True)

from pathlib import Path
import hashlib,json,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
image=Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-metal-bounds32-r39.img')
report=json.loads(Path(str(image)+'.verified.json').read_text())
assert hashlib.sha256(image.read_bytes()).hexdigest()==report['sha256']
assert report['kernel_source_sha256']=='951c8c9c4298583d8ab13c48505a98c837e007ccb483670e1448b646fe95a176'
assert '[  PASSED  ] 9 tests.' in (task/'.scratch/r39-nir-tests.log').read_text()
text=f'''\n\n## Build validation\n\n- Actual NIR lowering regression:9/9, including descriptor-index preservation.\n- Official iOS Turnip and Metal frontend builds passed; unchanged Rust bridge reused only after identity checks.\n- SPIR-V validation, recorded Mesa patch reverse-check,168-entry accelerator ABI, FAT/EFI/menu/buttons, ADT, boot arguments, signed code pages and packaged trust all passed.\n- Final plugin contains the exact validated shader and diagnostic/oracle markers.\n- Image:{image.name}\n- Bytes:{report['bytes']}; SHA256:{report['sha256']}\n- Kernel:{report['kernel_source_sha256']} (unchanged from r36-r38).\n- Boot arguments:{report['args_bytes']}; worst case:{report['args_with_runtime_max']}<1000.\n- Hardware result:pending. Only preload may be written.\n'''
for p in [task/'roadmap/r39_metal_bounds32.md',dev/'docs/30-r39-metal-bounds32.md']:
    s=p.read_text().replace('Status: source candidate, build and hardware verification pending.','Status: build and final image audits passed; hardware qualification pending.')
    p.write_text(s+text)
p=dev/'porting.toml';s=p.read_text().replace('尚未通过构建及硬件；详见 docs/30-r39-metal-bounds32.md。','NIR回归9/9和官方构建/最终镜像回读校验通过；实机仍待验证，详见 docs/30-r39-metal-bounds32.md。');p.write_text(s)
p=task/'roadmap/phase_1_progress.md';s=p.read_text();a=s.index('- 最新进度');b=s.index('\n',a)
s=s[:a]+'- 最新进度（2026-12-05）：见 [r39 R32 边界查询](r39_metal_bounds32.md)。r38已刷入并恢复COM31，完整采集确认GPU sub6/6退休，但BYTE8首轮仅8730/10240正确，Metal handoff0。r39去掉R8边界格式并调整转换顺序，补真实参数/长度回传；9项NIR回归、官方构建和最终镜像校验已通过，待仅刷preload实测。触摸/按键/背光内核保持r36版本；Metal系统合成尚未通过。'+s[b:];p.write_text(s)
s=(task/'.scratch/flash-r38.py').read_text().replace('r38','r39').replace('metal-byte32','metal-bounds32')
s=s.replace('994a86e3638dd11f608766cfe56449a26c36133134db7ea5c9e25cfd6b69bf08',report['sha256'])
(task/'.scratch/flash-r39.py').write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r39 READY',report['sha256'],flush=True)

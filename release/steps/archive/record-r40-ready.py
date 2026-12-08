from pathlib import Path
import hashlib,json,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
image=Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-metal-global32-r40.img')
report=json.loads(Path(str(image)+'.verified.json').read_text())
assert hashlib.sha256(image.read_bytes()).hexdigest()==report['sha256']
assert report['kernel_source_sha256']=='951c8c9c4298583d8ab13c48505a98c837e007ccb483670e1448b646fe95a176'
assert '[  PASSED  ] 15 tests.' in (task/'.scratch/r40-nir-tests.log').read_text()
text=f'''\n\n## Build validation\n\n- Actual NIR lowering regression:15/15, including exact partial-tail bounds, shifted offsets, null range, sparse masks and Mesa SSBO-to-global conversion. These are compiler tests, not GPU execution evidence.\n- Official iOS Turnip and Metal frontend builds passed; unchanged Rust bridge reused only after identity checks.\n- SPIR-V validation, recorded Mesa patch reverse-check,168-entry accelerator ABI, FAT/EFI/menu/buttons, ADT, boot arguments, signed code pages and packaged trust all passed.\n- Final plugin contains the exact validated shader and diagnostic/oracle markers.\n- Image:{image.name}\n- Bytes:{report['bytes']}; SHA256:{report['sha256']}\n- Kernel:{report['kernel_source_sha256']} (unchanged from r36).\n- Boot arguments:{report['args_bytes']}; worst case:{report['args_with_runtime_max']}<1000.\n- Hardware result:pending. Only preload may be written.\n'''
for p in [task/'roadmap/r40_metal_global32.md',dev/'docs/31-r40-metal-global32.md']:
    s=p.read_text().replace('Status: source candidate; builds and hardware pending.','Status: build and final image audits passed; hardware qualification pending.')
    p.write_text(s+text)
p=dev/'porting.toml';s=p.read_text().replace('构建和实机待验证；见 docs/31-r40-metal-global32.md。','NIR回归15/15、官方构建和最终镜像回读校验通过；实机资格校验待验证，见 docs/31-r40-metal-global32.md。');p.write_text(s)
p=task/'roadmap/phase_1_progress.md';s=p.read_text();a=s.index('- 最新进度');b=s.index('\n',a)
s=s[:a]+'- 最新进度（2026-12-05）：见 [r40 全局地址访问候选](r40_metal_global32.md)。r39实机GPU sub6/6退休，但BYTE8首轮仅8535/10240正确，长度回传异常，Metal handoff0。r40采用Mesa已有SSBO-to-global通路和精确软件范围；15项NIR回归、官方构建和最终镜像校验通过，待仅刷preload实测。触摸/按键/背光内核保持r36版本；Metal系统合成尚未通过。'+s[b:];p.write_text(s)
s=(task/'.scratch/flash-r39.py').read_text().replace('r39','r40').replace('metal-bounds32','metal-global32')
old='c6c179a1f168e6112c760d055306b69048a06bbad5b05256f4d38b51df506875'
assert s.count(old)==1
s=s.replace(old,report['sha256'])
(task/'.scratch/flash-r40.py').write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r40 READY',report['sha256'],flush=True)

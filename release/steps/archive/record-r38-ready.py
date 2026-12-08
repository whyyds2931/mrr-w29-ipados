from pathlib import Path
import hashlib,json,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
image=Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-a650-metal-byte32-r38.img')
report=json.loads(Path(str(image)+'.verified.json').read_text())
assert hashlib.sha256(image.read_bytes()).hexdigest()==report['sha256']
test=(task/'.scratch/r38-nir-tests.log').read_text()
assert '[  PASSED  ] 8 tests.' in test
text=f'''

## Validation and ready image

- Native NIR tests:8/8 passed, with assertions and nir_validate_shader enabled.
  Code under test is extracted from the actual modified tu_shader.cc and pinned
  IR3 size conversion; no replacement implementation. See .scratch/r38-nir-tests.log.
- iOS Turnip and Metal frontend compiled and linked; all SPIR-V shaders validated.
- Recorded Mesa patches reverse-check passed; exact-source cache identity regenerated.
- Final168-entry IOAcceleratorES ABI audit, FAT/EFI/menu/buttons, ADT, argument
  limits, trust and actual signed code-page hashes all passed.
- Final plugin contains the exact validated SPIR-V and byte qualification gate.
- Image:H:\\matepad-linux\\out\\ipados-r1\\{image.name}
- Bytes:{report['bytes']}; SHA256:{report['sha256']}
- Kernel:{report['kernel_source_sha256']} (same as r36/r37).
- Boot arguments:{report['args_bytes']}; worst case:{report['args_with_runtime_max']}<1000.
- Actual r38 GPU execution and Metal system scanout:pending. Only preload may be flashed.
'''
for p in [task/'roadmap/r38_metal_byte32.md',dev/'docs/29-r38-metal-byte32.md']:
    s=p.read_text().replace('Status: source and signed frontend built; compiler tests and final image pending.',
                           'Status:8 native tests and full image audit passed; awaiting hardware test.')
    p.write_text(s+text)
p=dev/'porting.toml';s=p.read_text().replace('禁止把构建结果当作实机通过。',
    '实际源码NIR回归8/8通过，iOS Mesa/前端/内核与最终镜像审计通过。r38实机仍待验证；详见 docs/29-r38-metal-byte32.md。');p.write_text(s)
p=task/'roadmap/phase_1_progress.md';s=p.read_text();a=s.index('- 最新进度');b=s.index('\n',a)
s=s[:a]+'- 最新进度（2026-12-05）：见 [r38 A650 字节访问转换](r38_metal_byte32.md)。r37已刷入并完成210秒采集，真实字节任务已退休但首轮仅5506/10240正确，Metal被测试拦下。r38改用对齐32位读与掩码原子写，8项实际NIR源码测试和最终镜像审计通过，待刷preload实测。触摸/按键/背光内核与r36相同；尚未宣称Metal系统合成成功。'+s[b:];p.write_text(s)
script=(task/'.scratch/flash-r37.py').read_text().replace('r37','r38').replace('metal-byte8','metal-byte32')
script=script.replace('7d16ded2d9a217c2b4c4ced4eb35c6b5a7679a62b2147e2cc847c78fce9d0e5a',report['sha256'])
(task/'.scratch/flash-r38.py').write_text(script)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r38 READY',report['sha256'],flush=True)

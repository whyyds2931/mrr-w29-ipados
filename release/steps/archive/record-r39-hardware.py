from pathlib import Path
import json,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
m=json.loads((task/'.scratch/mrr-live-20261205-044248/metadata.json').read_text())
text=f'''\n\n## Hardware result: failed qualification\n\nOnly preload was flashed to UDT6R21714000933/kona (sending4.566s, writing0.859s, both OKAY); reboot recovery succeeded.\nCapture `.scratch/mrr-live-20261205-044248` lasted240seconds, COM31, {m['bytes']}bytes. SHA256:{m['sha256']}. HELLO and seven STATUS replies succeeded, USB errors/rejections0.\n\nBYTE8 first round8535/10240 correct (the telemetry denominator20480 is the complete two-round test), stage9, pending0. GPU sub6/6 retired; coherent4/4; Metal handoff offers0/done0.\nOne retained detail row reports `facts src=0 dst=1 salt=19 len=256/512/32 first=b word=7a55300b`; the CPU oracle expects lengths2048/2048/259. The first byte and R32 input word agree.\nThe multirow failure snapshot was concurrently overwritten by a later setup4/vk=-3 client failure: do not treat its mixed per-buffer rows as one coherent result.\nSpringBoard/backboardd are running; watchdogd SIGTRAP persists. Hardware Metal composition remains unqualified.\n\nThe host now builds pinned Mesa's full IR3 compiler. A minimal query fixture through ir3_finalize_nir, the actual A650 byte pass and ir3_shader_create_variant verifies the size conversion becomes a mask, with no extra divide. This is not the full application's shader nor evidence of successful GPU execution. The full SPIR-V shows byte array strides1 and vector stride4.\n'''
for p in [task/'roadmap/r39_metal_bounds32.md',dev/'docs/30-r39-metal-bounds32.md']:
    s=p.read_text().replace('Status: build and final image audits passed; hardware qualification pending.','Status: flashed; hardware qualification failed; see result below.')
    p.write_text(s+text)
p=dev/'porting.toml';s=p.read_text().replace('实机仍待验证，详见 docs/30-r39-metal-bounds32.md。','已刷preload，实机8535/10240，stage9，长度256/512/32异常，Metal handoff0；详见 docs/30-r39-metal-bounds32.md。');p.write_text(s)
p=task/'roadmap/phase_1_progress.md';s=p.read_text().replace('待仅刷preload实测。触摸/按键/背光内核保持r36版本；Metal系统合成尚未通过。','已刷preload实测：BYTE8首轮8535/10240、长度256/512/32异常，handoff0。触摸/按键/背光内核保持r36版本；Metal系统合成尚未通过。');p.write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r39 hardware failure recorded',flush=True)

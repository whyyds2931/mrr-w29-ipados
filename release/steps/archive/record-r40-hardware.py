from pathlib import Path
import json,subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU');dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
capture=task/'.scratch/mrr-live-20261205-053103'
m=json.loads((capture/'metadata.json').read_text())
assert m['ended_utc'] and len(m['replies'])==8
text=f'''\n\n## Hardware result: qualification failed (2026-12-05)\n\nOnly preload flashed to UDT6R21714000933/kona; send4.561s and write1.127s both OKAY. Reboot recovery succeeded.\nCapture `.scratch/mrr-live-20261205-053103`:240 seconds on COM31, {m['bytes']} bytes, SHA256:{m['sha256']}. HELLO and seven STATUS replies OK, USB errors/rejections0.\n\nThe first completed BYTE8 round reports8422/10240 matching bytes (telemetry20480 is the two-round denominator), setup0, vk0, stage9, pending0. GPU submissions6/6 retired. Buffer good counts2048/1760/1793/1028/1793; first mismatches b1[1]1e→a5, b2[3]8b→a5, b3[4]0b→a5, b4[0x103]18→a5. All eight facts words remained0xa5a5a5a5. These observations indicate missing expected writes, not successful execution; do not treat matching untouched bytes as work completed.\n\nThe complete initial detail snapshot is retained at console lines1140–1144 and repeated before a later client overwrites it with setup4/vk=-3. Later zero facts belong to that setup failure. GPU handoff offers0/done0. SpringBoard and backboardd run; Metal composition remains unqualified. FSR0x400 by itself is the context format bit, not evidence of a new translation fault (as documented in the T970 reference).\n\nUser requested renewed comparison with the complete working A650 reference. The gts7xlwifi main2/main7 documentation establishes system composition on A650 with an earlier userspace stack; current MRR uses a newer translator. Prioritize a matched-stack and carry comparison before further experimental byte-lowering variants.\n'''
for p in [task/'roadmap/r40_metal_global32.md',dev/'docs/31-r40-metal-global32.md']:
    s=p.read_text().replace('Status: build and final image audits passed; hardware qualification pending.','Status: flashed; hardware qualification failed; see result below.')
    p.write_text(s+text)
p=dev/'porting.toml';s=p.read_text().replace('实机资格校验待验证，见 docs/31-r40-metal-global32.md。','已刷preload，实机首轮8422/10240，facts保持a5，GPU6/6但handoff0；见 docs/31-r40-metal-global32.md。');p.write_text(s)
p=task/'roadmap/phase_1_progress.md';s=p.read_text().replace('待仅刷preload实测。触摸/按键/背光内核保持r36版本；Metal系统合成尚未通过。','已刷preload：首轮8422/10240，facts保持a5，GPU6/6但handoff0。转向完整A650参考栈差异核对。触摸/按键/背光内核保持r36版本；Metal系统合成尚未通过。');p.write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('r40 hardware evidence recorded')

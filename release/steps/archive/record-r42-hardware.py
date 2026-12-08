from pathlib import Path
import hashlib
import json
import subprocess
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
base=Path('/home/whyyds/ipados-research/repos')
board=base/'UniXNU-mrr_w29'
capture=task/'.scratch/mrr-live-20261205-090724'
meta=json.loads((capture/'metadata.json').read_text())
assert hashlib.sha256((capture/'raw.bin').read_bytes()).hexdigest()==meta['sha256']
assert meta['bytes']==436719 and 'error' not in meta
log=(capture/'console.txt').read_text(errors='replace')
assert 'REF42 PASS fill=1024 c=1024 tri=512 bad=0' in log
assert 'offers=3 done=3 failed=0 abandoned=0' in log
assert 'sub 359/359 t3' in log
(board/'docs/34-r42-matched-a650-stack.md').write_text((task/'roadmap/r42_matched_a650_stack.md').read_text())
p=board/'porting.toml'
s=p.read_text()
before,gpu=s.split('id = "gpu"',1)
finding='2026-12-05 r42真机：仅刷preload成功，COM31采集240秒。REF42 PASS fill1024/compute1024/triangle512/bad0，Metal创建成功，GPU_HANDOFF offers3/done3/failed0，最终sub359/359；证明真实计算/渲染及少量系统画面GPU交接。仍有等待超时t3、最长20.425秒，后续交接停在3，多进程枚举一次vk=-3；不宣称流畅或完全修复。见 docs/34-r42-matched-a650-stack.md。'
if finding not in gpu:
    gpu=gpu.replace('findings = [','findings = [\n  '+json.dumps(finding,ensure_ascii=False)+',',1)
    p.write_text(before+'id = "gpu"'+gpu)
report=dict(image_sha256=meta['image_sha256'],capture=str(capture),capture_sha256=meta['sha256'],
            capture_bytes=meta['bytes'],fill_words=1024,compute_words=1024,triangle_pixels=512,bad_pixels=0,
            handoff_offers=3,handoff_done=3,handoff_failed=0,submissions=359,retired=359,wait_timeouts=3,
            max_commit_to_complete_ms=20425,sustained_composition_verified=False,touch_interaction_verified=False)
(task/'.scratch/r42-hardware-result.json').write_text(json.dumps(report,indent=2)+'\n')
subprocess.run(['/home/whyyds/ipados-research/metal-r34/py311-bin/python3','scripts/porting-record.py','check','--device',str(board)],cwd=base/'UniXNU',check=True)
print(json.dumps(report,indent=2))

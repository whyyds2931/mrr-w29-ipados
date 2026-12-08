"""Record observed r44 hardware results; never infer smooth rendering from a successful flash."""
import hashlib,json,re,sys
from pathlib import Path
task=Path(__file__).resolve().parent.parent
capture=task/'.scratch'/sys.argv[1]
meta=json.loads((capture/'metadata.json').read_text())
assert 'ended_utc' in meta and 'error' not in meta,meta
assert meta['image_sha256']=='87a062cdba9cca66cfe2ed19b28546aeda3003e54469d2dfc5e67763498a30bd'
assert hashlib.sha256((capture/'raw.bin').read_bytes()).hexdigest()==meta['sha256']
log=(capture/'console.txt').read_text(encoding='utf-8',errors='replace')
assert 'tag=mrr-r44-scanout' in log
frames=re.findall(r'P44 (\d+)/(\d+) r(\d+) v(\d+)/(\d+) t(\d+) a(\d+) w(\d+) q(\d+) x(\d+)',log)
keys=['frames','failures','result','verified','mismatch_rows','last_ms','average_ms','dependency_wait_ms','vector_check','vector_frames']
last=dict(zip(keys,map(int,frames[-1]))) if frames else None
handoffs=re.findall(r'GPU_HANDOFF requested=(\d+) stage=(\d+) ready=(\d+) offers=(\d+) done=(\d+) failed=(\d+) abandoned=(\d+)',log)
touches=re.findall(r'MRR TOUCH stage=(\d+) pid=[0-9a-f]+ frames=(\d+) reports=(\d+) errors=(\d+)',log)
report=dict(image_sha256=meta['image_sha256'],capture=str(capture),raw_sha256=meta['sha256'],bytes=meta['bytes'],
            basic_gpu_pass='REF42 PASS fill=1024 c=1024 tri=512 bad=0' in log,
            last_presentation=last,last_handoff=list(map(int,handoffs[-1])) if handoffs else None,
            last_touch=list(map(int,touches[-1])) if touches else None,
            performance_improvement_verified=False)
(task/'.scratch/r44-hardware-result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
doc=task/'roadmap/r44_scanout_optimization.md'
s=doc.read_text(encoding='utf-8').replace('当前尚未刷入 r44。需要用户手动进入 fastboot 后仅刷 preload，再采集 q/x 和交互耗时。','已仅刷入 preload，Sending/Writing 和 reboot 均返回 OKAY，记录见 `.scratch/r44-fastboot-flash.json`。')
s+='\n## 真机采集 '+capture.name+'\n\n'
s+=f'USB 原始数据 {meta["bytes"]} 字节，SHA256 `{meta["sha256"]}`。\n\n'
s+='```json\n'+json.dumps(report,indent=2,ensure_ascii=False)+'\n```\n\n'
s+='以上是本次采集的实际计数；低帧数/静止画面不能直接当作帧率基准。优化是否改善连续交互，还需结合用户体验及同负载对比。\n'
doc.write_text(s,encoding='utf-8')
print(json.dumps(report,indent=2))

from pathlib import Path
import json,subprocess
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
base=Path('/home/whyyds/ipados-research/repos')
board=base/'UniXNU-mrr_w29'
(board/'docs/36-r44-scanout-optimization.md').write_text((task/'roadmap/r44_scanout_optimization.md').read_text())
p=board/'porting.toml';s=p.read_text();a,b=s.split('id = "gpu"',1)
finding='2026-12-05 r44：r43交互补采仍卡顿，240→476次GPU交接/65秒、末次PF平均71ms；row25 t是GPU fence超时，纠正r43等画面解释。基于真实全屏复制成本添加四像素向量scanout，保留alpha、非对齐scalar回退、启用前真机像素/guard校验及等待耗时。不是已证实根因修复；仅preload用户态addon变化，硬件参数不变，见docs/36-r44-scanout-optimization.md。'
if finding not in b:
    b=b.replace('findings = [','findings = [\n  '+json.dumps(finding,ensure_ascii=False)+',',1)
    p.write_text(a+'id = "gpu"'+b)
subprocess.run(['/home/whyyds/ipados-research/metal-r34/py311-bin/python3','scripts/porting-record.py','check','--device',str(board)],cwd=base/'UniXNU',check=True)

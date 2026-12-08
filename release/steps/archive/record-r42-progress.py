from pathlib import Path
import json
import hashlib
import subprocess
base=Path('/home/whyyds/ipados-research')
root=base/'reference-r42/UniXNU'
active=base/'repos/UniXNU'
board=base/'repos/UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
for source,name in [('r41_apriv_diagnostic.md','33-r41-apriv-diagnostic.md'),('r42_matched_a650_stack.md','34-r42-matched-a650-stack.md'),('a650_reference_stack_review.md','32-a650-reference-stack-review.md')]:
    (board/'docs'/name).write_text((task/'roadmap'/source).read_text())
p=board/'porting.toml'
s=p.read_text()
anchor='id = "gpu"'
before,gpu=s.split(anchor,1)
marker='r42配套用户态'
if marker not in gpu:
    finding='2026-12-05 r41实机240秒：APRIV=0x6e稳定，0xE12=1为Mesa A650正常设置；BYTE8仍失败且handoff0。r42配套用户态在独立目录重建core62be7bc/AdrenoMetal83b6678/runtime555b13d/Mesa85fda3b及参考补丁，复用本机内核；发布前保留真实fill/compute/render回读门，超时保留在途资源。当前无r42实机结论，见 docs/33-r41-apriv-diagnostic.md 与 docs/34-r42-matched-a650-stack.md。'
    gpu=gpu.replace('findings = [','findings = [\n  '+json.dumps(finding,ensure_ascii=False)+',',1)
    p.write_text(before+anchor+gpu)
inputs=json.loads((task/'.scratch/r42-build-inputs.json').read_text())
for name in ['scripts/build-turnip-darwin.py','scripts/build-adreno-metal-plugin.py','scripts/build-adreno-metal-bridge.py','scripts/gen-turnip-smoke-shaders.py','scripts/make-owner-trust-bundle.py']:
    inputs['host_recipe_files'][name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
inputs['gop_wire_header_sha256']=hashlib.sha256((root/'drivers/GopFramebuffer/NativeGOPWire.h').read_bytes()).hexdigest()
inputs['plugin_worktree_diff_sha256']=hashlib.sha256(subprocess.check_output(['git','-C',str(root/'drivers/AdrenoMetal'),'diff','HEAD','--binary'])).hexdigest()
inputs['mrr_failure_header_sha256']=hashlib.sha256((root/'drivers/AdrenoMetal/NativeMetalFailure.h').read_bytes()).hexdigest()
(task/'.scratch/r42-build-inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
subprocess.run(['/home/whyyds/ipados-research/metal-r34/py311-bin/python3','scripts/porting-record.py','check','--device',str(board)],cwd=active,check=True)

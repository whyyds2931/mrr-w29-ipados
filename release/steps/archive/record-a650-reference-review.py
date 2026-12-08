from pathlib import Path
import subprocess,sys
root=Path('/home/whyyds/ipados-research/repos/UniXNU');dev=root.parent/'UniXNU-mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
text='''# A650 reference stack review — 2026-12-05

## Confirmed reference and limitation

The local UniXNU-gts7xlwifi README and T970-GPU-FAULT-FREEZE.md document
iPadOS17.7.11 system composition on SM8250/Adreno650 (Tab S7+).
This is the same GPU family as MRR's Snapdragon870, not the same board.
The reference also documents intermittent GPU faults, stutter and rotation resets;
it is a useful executed baseline, not a guarantee of fault-free operation.

## Exact matched versions

| Layer | T970 main2/main7 reference | Current MRR r40 |
| --- | --- | --- |
| Core | 62be7bc54266f0a731796ee71395963abccc0687 | newer working core |
| AdrenoMetal | 83b667824cb88c89473480cdf0c2c7276cd3ffc8 plus device carries | 85832c3afdbc289f95b1939cd47ef8c33d87d0d5 plus MRR qualification |
| Translator/runtime | steelbrain/metal2vulkan 555b13d57e09bff70996a88cff64f1275256d5cf | UniXNU/metal2vulkan 87a869f7fc4b73265d4812c40d8cccb6a83c7b17 |
| Mesa | 85fda3b36405bcaea8bffc64aa4f2651dc90770d plus reference carries | same base, newer carries and r37–r40 experiments |

Core and AdrenoMetal pins were checked against GitHub Git tree responses today.
Selected old runtime sources were freshly retrieved by exact commit; URLs and
SHA256 values are in .scratch/a650-reference-review/retrieval.json.
The full reference stack has NOT yet been built or tested on MRR.

## Concrete compatibility difference

Old runtime device/create.rs:1429 enable_set uses the reported description's
recommended_enables; create_on:1850 queries that description and derives a
profile. Old device/derive.rs:62 checks the Vulkan1.2 baseline and feature
invariants; storage_buffer_8bit is a reported capability, not a universal
creation prerequisite in this path. The presence of StorageBuffer8BitAccess
in old description.rs's Vulkan1.4 feature list is NOT a Vulkan1.2 hard floor.

Current runtime floor.rs explicitly defines requirements for every device.
Its feature list requires StorageBuffer16BitAccess and StorageBuffer8BitAccess
(lines536/537 in this checkout). This is a materially different runtime contract.
MRR's recent experimental Mesa byte-storage changes tried to satisfy the new
contract before creating Metal; they are not the tested T970 stack.
The new contract is a confirmed compatibility obstacle; it does NOT by itself
prove the root cause of the r37–r40 shader readback failures.

## Reuse boundary

Reuse the matched frontend/runtime/Mesa recipe together and review T970 carries:
- XR10/sRGB presentation policy and constant/linear-texture alignment answers.
- Runtime-specific shader cache isolation.
- Turnip BO retirement/lifetime patch and kernel submission ABI.

Keep MRR Linux-derived power/firmware/IOMMU/display configuration, touch and
menu buttons. Do not copy Samsung panel addresses, power sequences or firmware.
Do not remove requirements from the new runtime to claim support; the proposed
comparison is a separate complete earlier stack with its own supported paths.
Check the old plugin ABI and real compute/render/IOSurface/scanout before
claiming system Metal works. r40's failed byte qualification stays recorded.

## Current hardware blocker

r40 preload flashed successfully; GPU6/6 completed, but first-round readback
matched8422/10240 and facts stayed0xa5a5a5a5. Handoff0. The process still uses
CPU presentation. Matching untouched bytes is not a measure of GPU progress.
Capture: .scratch/mrr-live-20261205-053103 (375479 bytes,
SHA2562df830c76b829bf8c798bda390f347b975493b7ceb2c03699b525a6daf462f4c).
No r41 image exists and no reference-stack success on MRR is claimed.
'''
(task/'roadmap/a650_reference_stack_review.md').write_text(text)
(dev/'docs/32-a650-reference-stack-review.md').write_text(text)
p=dev/'porting.toml';s=p.read_text();i=s.index('  "r40: ')
s=s[:i]+'  "A650参考栈复核：gts7xlwifi已记录iPadOS系统合成；重新从上游核对core62be7bc、AdrenoMetal83b6678、转译器555b13d。旧runtime按查询能力推导路径，当前87a869f的floor硬性要求8/16位存储，属于明确兼容差异，但不是r40读写错误根因证明。后续优先完整配套栈对照，保留MRR板级参数；尚未移植构建，见 docs/32-a650-reference-stack-review.md。",\n'+s[i:];p.write_text(s)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(dev)],check=True)
print('Matched-stack review recorded; no r41 build or hardware success claimed')

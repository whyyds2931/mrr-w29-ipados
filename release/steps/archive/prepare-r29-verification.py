from pathlib import Path
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
v=(task/'verify-r28.py').read_text().replace('r28','r29').replace('GT7382 FIFO receive readiness','GT7382 power and reset')
v=v.replace("b'MRR TOUCH_XFER phase=',", "b'MRR TOUCH_XFER phase=',b'MRR TOUCH_POWER step=',")
v=v.replace("'_mrr_touch_trace',", "'_mrr_touch_trace','_mrr_touch_power',")
(task/'verify-r29.py').write_text(v)
f=(task/'finalize-r28.py').read_text().replace('r28','r29').replace('touch-fifo','touch-power')
f=f.replace('2ef8b892707fffc57ba704d4c6611c40d0019c677fb5fe9642f2b3937aea3529','9de3e4075c95b6e2f9f65b26e9ab49248b82dd8d82dda60a7fda702008e07f70')
(task/'finalize-r29.py').write_text(f)

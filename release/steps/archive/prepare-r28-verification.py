from pathlib import Path
import sys,re
assert re.fullmatch('[0-9a-f]{64}',sys.argv[1])
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
v=(task/'verify-r27.py').read_text().replace('r27','r28').replace('GT7382 I2C clock initialization','GT7382 FIFO receive readiness')
v=v.replace("b'MRR TOUCH_CLOCK dfs=',", "b'MRR TOUCH_CLOCK dfs=',b'MRR TOUCH_XFER phase=',b'MRR TOUCH_PINS sda=',")
v=v.replace("'_mrr_touch_clock',", "'_mrr_touch_clock','_mrr_touch_trace','_mrr_touch_pins',")
(task/'verify-r28.py').write_text(v)
f=(task/'finalize-r27.py').read_text().replace('r27','r28').replace('touch-clock','touch-fifo')
f=f.replace('188878b540c478ec36217f1ab7280508a69308756a7b8d90b0feddf2472ab592',sys.argv[1])
(task/'finalize-r28.py').write_text(f)

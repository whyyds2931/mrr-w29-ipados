from pathlib import Path
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
v=(task/'verify-r26.py').read_text().replace('r26','r27').replace('touch handoff and power key','GT7382 I2C clock initialization')
v=v.replace("b'MRR TOUCH_SETUP if=',", "b'MRR TOUCH_SETUP if=',b'MRR TOUCH_CLOCK dfs=',b'MRR TOUCH_DFS ',")
v=v.replace("'_mrr_touch_setup',", "'_mrr_touch_setup','_mrr_touch_clock',")
(task/'verify-r27.py').write_text(v)
f=(task/'finalize-r26.py').read_text().replace('r26','r27').replace('input-handoff','touch-clock')
f=f.replace('ff55abecf76ec4b60610c05be3f18968d535d9aadd3261e715b60a21eed22331','188878b540c478ec36217f1ab7280508a69308756a7b8d90b0feddf2472ab592')
(task/'finalize-r27.py').write_text(f)

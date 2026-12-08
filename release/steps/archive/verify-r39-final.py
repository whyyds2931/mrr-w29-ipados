import subprocess
import sys
from pathlib import Path

root=Path('/home/whyyds/ipados-research/repos/UniXNU')
build=root/'out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29'
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
subprocess.run([sys.executable,str(root.parent/'UniXNU-mrr_w29/scripts/check-mrr-metal-abi.py'),
                '--kernel',str(build/'kernel/kernel.macho'),'--report',str(build/'kernel/kernel.json'),
                '--plan',str(build/'tree/scripts/data/ioaccelerator-base-abi.json'),
                '--prelink-kit',str(root/'kits/XnuPrelink'),
                '--output',str(root.parent/'UniXNU-mrr_w29/.scratch/r39-accelerator-abi.json')],check=True)
subprocess.run([sys.executable,str(task/'finalize-r39.py')],check=True)
subprocess.run([sys.executable,str(root/'scripts/porting-record.py'),'check','--device',str(root.parent/'UniXNU-mrr_w29')],check=True)

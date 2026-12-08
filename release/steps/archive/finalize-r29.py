import hashlib,shutil,subprocess
from pathlib import Path
root=Path('/home/whyyds/ipados-research/repos/UniXNU/out/mrr-w29/ipados-17.7.11-21H461/mrr_w29')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
out=Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-touch-power-r29.img')
assert hashlib.sha256((root/'kernel/kernel.macho').read_bytes()).hexdigest()=='9de3e4075c95b6e2f9f65b26e9ab49248b82dd8d82dda60a7fda702008e07f70'
assert not out.exists()
shutil.copyfile(root/'payload/payload.img',out)
for name in ('UNIXNU.EFI','DarwinBoot.efi'):
    subprocess.run(['mcopy','-o','-i',str(out),str(task/'.scratch/r21-efi'/name),'::/EFI/UniXNU/'+name],check=True)
subprocess.run(['/usr/bin/python3.11',str(task/'.scratch/verify-r29.py'),'/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-data-capacity-r24.img',str(out)],check=True)

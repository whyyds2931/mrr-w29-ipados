import hashlib,shutil,subprocess
from pathlib import Path
root=Path('/home/whyyds/ipados-research/repos/UniXNU/out/mrr-w29/ipados-17.7.11-21H461/mrr_w29')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS')
out=Path('/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-input-handoff-r26.img')
assert hashlib.sha256((root/'kernel/kernel.macho').read_bytes()).hexdigest()=='ff55abecf76ec4b60610c05be3f18968d535d9aadd3261e715b60a21eed22331'
assert not out.exists()
shutil.copyfile(root/'payload/payload.img',out)
for name in ('UNIXNU.EFI','DarwinBoot.efi'):
    subprocess.run(['mcopy','-o','-i',str(out),str(task/'.scratch/r21-efi'/name),'::/EFI/UniXNU/'+name],check=True)
subprocess.run(['/usr/bin/python3.11',str(task/'.scratch/verify-r26.py'),'/mnt/h/matepad-linux/out/ipados-r1/payload-mrr-w29-data-capacity-r24.img',str(out)],check=True)

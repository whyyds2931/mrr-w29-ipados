"""Build the MRR handoff fix on the existing E: recovery distro; preserve r34 artifacts."""
import os
import subprocess
from pathlib import Path

root = Path('/home/whyyds/ipados-research/repos/UniXNU')
python = '/home/whyyds/ipados-research/metal-r34/py311-bin/python3'
env = os.environ.copy()
env['UNIXNU_UEFI'] = '/home/whyyds/uefi-sheng'
env['PATH'] = '/home/whyyds/ipados-research/metal-r34/py311-bin:' + str(root/'out-r30-fresh/tools') + ':/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'
subprocess.run([python, 'scripts/porting-record.py', 'check', '--device', '../UniXNU-mrr_w29'], cwd=root, env=env, check=True)
build = root/'out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29'
subprocess.run([python, '../UniXNU-mrr_w29/scripts/check-mrr-metal-abi.py',
                '--kernel',str(build/'kernel/kernel.macho'),'--report',str(build/'kernel/kernel.json'),
                '--plan',str(build/'tree/scripts/data/ioaccelerator-base-abi.json'),
                '--prelink-kit',str(root/'kits/XnuPrelink'),
                '--output',str(root.parent/'UniXNU-mrr_w29/.scratch/r34-accelerator-abi.json')],cwd=root,env=env,check=True)
plugin = root / 'build/adreno-metal-plugin'
command = [python, 'unixnu', 'build', 'kernel', 'payload', '-D', '../UniXNU-mrr_w29',
           '--out', 'out-r30-fresh', '--uefi', env['UNIXNU_UEFI'],
           '--kernelcache', str(root/'out/ipsw/21H461/kernelcache.decompressed'),
           '--data-ramdisk', '/home/whyyds/ipados-research/seeds/data-seed.dbr',
           '--owner-trust-cache', str(plugin/'owner-trust.bundle'),
           '--gpu-addon', str(plugin/'mrr-r34-metal.gpuaddon'),
           '--unique-chip-id', '77441c65b8f4767b', '-j', '8']
log = Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch/r35-build.log')
print('Building kernel and payload; log:', log, flush=True)
with log.open('w') as output:
    result = subprocess.run(command, cwd=root, env=env, stdout=output, stderr=subprocess.STDOUT)
print('Build exit:', result.returncode, flush=True)
raise SystemExit(result.returncode)

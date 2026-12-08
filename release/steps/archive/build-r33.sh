#!/usr/bin/env bash
set -euo pipefail
cd /home/whyyds/ipados-research/repos/UniXNU
export UNIXNU_UEFI=/home/whyyds/uefi-sheng
export PATH=/home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/tools:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
/usr/bin/python3.11 unixnu build kernel package payload \
  -D ../UniXNU-mrr_w29 --out out-r30-fresh --uefi "$UNIXNU_UEFI" \
  --kernelcache /home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/bootstrap-device/.cache/firmware/kernelcache.macho/kernelcache.release.ipad7.decompressed \
  --data-ramdisk /home/whyyds/ipados-research/seeds/data-seed.dbr \
  --trust-cache /home/whyyds/ipados-research/repos/UniXNU/out-r30-fresh/trust/original-static-system.bundle \
  --unique-chip-id 77441c65b8f4767b -j 8 \
  > /mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch/r33-build.log 2>&1

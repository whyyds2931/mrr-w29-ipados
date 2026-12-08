# r18: display family startup gate (2026-12-03)

## Observed result

r17 (`5f6525a84322c012f3b50102ad18f1da772f9e0b60764526820ef4da2018b50a`)
was written only to preload. The user photographs 1796285829855.jpg and
1796285817790.jpg show the retained DarwinBoot frame, framebuffer 1600x2560,
stride 6400 and display=1. A retained loader frame does not locate a CPU stall.
Earlier r15 reached a userspace Unix syscall; r17 newly enabled the display archive.

## Cross-project source review

| Reference | Evidence | Applicability |
| --- | --- | --- |
| MatePad 11 / UniXNU-dby_w09 | board.toml passes offline-mobile-graphics-load=1; LegacyDisplayProbe.cpp registers and then starts the display after IOBSD publication | Same OS/SoC startup dependency; MRR omitted the load argument despite carrying register/client arguments |
| Tab S7+ / UniXNU-gts7xlwifi | board.toml passes the load gate; comments around v16-v22 identify non-primary display/PM refusal when an older loader interprets -v as text mode | Confirms the same required load gate. Do not blindly remove -v: the actual MRR photograph says display=1, and its loader revision differs |
| Xiaomi Pad 5 Pro / UniXNU-elish | board.toml is a first-boot/UFS-probe scaffold, not a demonstrated lock-screen path | Useful for hardware and loader comparisons, not a qualified userspace-display recipe |
| Selected UniXNU XNU and GopFramebuffer sources | Generated bsd/kern/bsd_init.c native_mobile_graphics_load_probe returns unless offline-mobile-graphics-load is nonzero, then loads IOMobileGraphicsFamily; only a successful load plus legacy-register calls native_legacy_display_probe | Direct evidence for the missing MRR registration path, independent of another board's success claims |

The selected MRR LegacyDisplayProbe.cpp is equivalent to dby_w09 apart from
a trailing blank line. Its early probe sets pendingLegacyDisplay after class
registration and init. Its late probe runs other component probes, then returns
if pendingLegacyDisplay is null. Linking the archive alone cannot establish this
pending object. The r17 payload.json command line confirms the missing load gate.

## Change and verification scope

r18 adds offline-mobile-graphics-load=1 and labels the menu entry with r18.
It uses the existing r17 kernel, EFI files, TrustCache and packed Data seed.
The generated ADT differs only in its fresh 256-byte random-seed; all hardware
and device-identity properties are unchanged.
No constructor or PM implementation changes are justified by the current evidence.
The payload must be read back after packing to check the effective command line
and component hashes, rather than relying on board.toml alone.

The 32 MiB Data seed is a separate capacity concern; no ENOSPC runtime evidence
has been captured. Growing an APFS container needs the supported seed workflow,
not merely changing the packed header. No Data size or persistent-storage setting
is changed for this display fix.

Hardware acceptance remains pending until r18 is booted and the actual display
result is reported. Flash target is preload only, serial UDT6R21714000933.

## Build and attempted deployment

Built with Python 3.11 via the existing unixnu build payload command, OS 17,
original-static-system.bundle, owner-data-32m.dbr and the existing device seed.
Porting-record check: 15 structured areas checked. Payload patch log confirms
no reset probe and panic screen. Reinserted the existing UNIXNU.EFI and
DarwinBoot.efi in EFI/UniXNU, then read all inputs back with mtools.

Artifact: H:/matepad-linux/out/ipados-r1/payload-mrr-w29-display-load-r18.img

- Bytes: 218103808
- SHA-256: 7489ba04dc6b819607bf8f6a77c45504fb5afd6d332fd4d22310202f01da43e4
- Command line: 542 bytes; sole added argument offline-mobile-graphics-load=1
- Kernel: 694c40c880795a6cc6bf0997fa25ccc7aac967a8daa7c6ebaf8becc767d1668f
- ADT: 7f55a378a0782ef76f46e88991d5fd9d6d4ec2cce8dde32d3bfd6d0822194bef
- TrustCache: 7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7
- Data seed: 20cc7b7211b78b722c1039c1c8e5c0e503e0c9f2ecbf6f077e054cafe2d00328
- UNIXNU.EFI: fdda8acf604ac616b1e4e2fd478a7802f1deaccbb81423ec2fb906816103da92
- DarwinBoot.efi: 623d508a81c88397e198e180eb105941ca7727790904fd4a0a2d07066449bb48

The independent readback script .scratch/compare-display-payload.py checks the
effective config against r17, identical binary inputs, and that random-seed is
the only ADT change. It passed on the final image. No ShengHidInput in the ADT.

Before flashing, serial UDT6R21714000933 answered product=kona and
partition-size:preload=0x57800000. The first flash attempt failed while Sending
preload with AdbWriteEndpointSync error 31; no Writing preload phase was reached.
Subsequent read-only product/partition queries failed with error 121. Windows
still enumerated the Android USB interface; no leftover fastboot process held it.
PnP restart of that exact USB instance was denied by Windows. The user reported
reconnecting and then restarting into fastboot; communication was still not
recovered at that checkpoint; the initial attempt did not flash r18.

On the user's subsequent request to recheck, the same device immediately answered
product=kona and partition-size:preload=0x57800000. The image size and SHA-256
were checked again. Retrying the same preload flash succeeded: Sending 212992 KB
OKAY (4.567 s), Writing preload OKAY (1.273 s), exit code 0; fastboot reboot also
returned OKAY. The unsupported read-only fetch:super optimization preceded the
successful preload transfer and did not write super. No other partition was
written. r18 is now flashed; userspace display acceptance still awaits the actual
panel result.

## Updated panel observation

The user corrected the initial retained-frame report: after waiting, r18 replaced
the loader/menu/stage bands with a black screen and a white Apple startup logo
(1796304659963.jpg). The user reports that this logo has remained for 2-5 minutes.
This establishes a later visible drawing stage, not a lock screen, SpringBoard
readiness, or proof of a whole-kernel deadlock. The logo producer has not been
identified from runtime evidence. Do not describe r18 as still stopping at the
loader handoff. A host check at this observation found no matching XNU CDC/Apple/
Huawei USB interface, no present serial port, and no fastboot device. Therefore
there is no live kernel log or heartbeat to distinguish startup delay, a blocked
service, and a CPU hang. Keep this boot for observation; no new flash was made.

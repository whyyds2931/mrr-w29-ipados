# RamBlock

RAM-backed block device and sparse seed storage.

used for the RAM-backed Data volume and the optional persistent overlay.

The device reports a solid state medium (`Device Characteristics`, `Medium
Type`), which XNU reads through DKIOCISSOLIDSTATE for its I/O throttle periods,
read-ahead and page-in cluster sizes, and the swap thresholds when the swap
files live on it.

Build and interface details: [documentation](https://unixnu.com/drivers/ram-block). Component sources and dependencies: [catalog](https://unixnu.com/reference/components).

## Direct mode

For temporary bring-up without a persistent store, `ram-data-volatile-mib=N`
explicitly selects writable sparse RAM for a packed seed up to 16 GiB logical.
N is the resident data budget in MiB (minimum 16, maximum one quarter of physical
RAM); the pointer table additionally uses at most 32 MiB. The seed identity is
unchanged. This mode never opens the persistent store and loses writes at reboot.
At the budget, new-page writes return the existing allocation failure with a
truthful partial byte count; allocated-page overwrites and reads still work.
Without the argument the existing large-disk persistent behavior is unchanged.
`Test/volatile.cpp` exercises 8-GiB high offsets and budget exhaustion.

With the persistent store open read-write, changed pages live only in the store
window (`PersistOverlay.h`) and the seed answers for the rest (`DirectDisk.h`).
Requests run concurrently: reads take no lock; a write holds its page range and
the flush lock shared and commits its bitmap bits under one lock; a flush holds
the flush lock exclusive, so every bit it writes names a page its first sync made
durable. Staging buffers come from a pool of eight.

The store runs write back when the board offers cached writes, unless
`data-fua=1`: a synchronize, or the idle timer 5 s after a write, makes the
pages and then their bitmap blocks durable. A synchronize with no write since
the last flush sends no command.

`Test/concurrent.cpp` runs readers, writers, a flusher and power-loss snapshots
with the same lock structure in write-back and write-through modes; build it
with `-fsanitize=thread` as well. `Test/writeback.cpp` covers flush failures.

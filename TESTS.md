[Overview](README.md) · [Build](BUILD.md) · [Installation](INSTALL.md)

# What ran on the HS-210

One fanless [QNAP HS-210](https://www.qnap.com/en-gr/product/hs-210/specs/hardware),
Kirkwood 88F6282 at 1.6 GHz, 512 MiB, two SATA disks, Gigabit Ethernet.
The hardware run used Linux 6.12.121, Debian 13.8 armel and PBS 4.2.15.
The PVE client was 4.2.16. Debian package updates can change the kernel
patch level on a fresh build. The data and metadata profiles were Btrfs RAID1.

## Live container

PVE created an LVM-thin snapshot of a running unprivileged Debian 13 LXC.
The filesystem was briefly frozen and thawed. No database-specific
quiescing took place. PVE sent the backup directly to PBS over the LAN.
Restore and PBS verification ran sequentially. This test did not use a
scheduled pull, client-side encryption or a simultaneous scrub.

| Operation | Measured result |
| --- | --- |
| Root archive | 13.634 GiB logical, 1.989 GiB reused, 11.645 GiB new before compression, 4.301 GiB compressed |
| Backup | 28 min 57 s overall. PBS reported 6.885 MiB/s of new data over 1,731.85 s |
| Restore | 13 min 35 s overall. PVE reported 17.256 MiB/s over 809.1 s for the root archive |
| Verify | 21 min 29 s wall time. One read thread and one verification thread. 3.89 MiB/s stored and 10.48 MiB/s decoded for root.pxar |
| Integrity | PBS reported zero errors for the root archive, configuration and catalog. Device error counters were zero on both disks |

The transfer and verification counters measure different things. Repeated
chunks can be referenced more than once. The figures are one observation
with this workload, with possible cache effects.

We calculated SHA-256 digests from the read-only snapshot and from the
restored ext4 volume before boot. All 222,696 compared regular files
matched. We also compared paths, symlink targets, modes and numeric
owners. The only extra file was the 47-byte PBS exclusion list
`/.pxarexclude-cli`. The comparison skipped temporary paths, lost+found
and special files. It did not check extended attributes, ACLs or hard-link
topology in the large container.

The restored guest had a separate ID and disk, no virtual NIC, no default
route and autostart disabled. Two services initially failed to bind their
configured IP. Assigning that address temporarily as a host-only /32 on
loopback inside the isolated network namespace allowed both to start.
Five Docker services ran with the same seven application TCP listeners
as the original. A sixth service was already stopped at the source.
External integrations, live calls and business transactions were outside
the test. We shut down the restored guest and revoked the test access.

## Small control run

A stopped Debian 13 container produced 526.068 MiB of root data and
180.929 MiB compressed. PVE reported 7.043 MiB/s for backup and
18.971 MiB/s for restore. PBS verified at 10.51 MiB/s decoded with zero
errors. Systemd reached running state. A random 2 MiB file, an independent
marker, two system files, a hard link, a symlink, ownership and mode passed.

## Repeat on your own hardware

1. Verify the TLS certificate fingerprint over pinned root SSH. Use a
   temporary PBS user and API token with [DatastoreBackup](https://pbs.proxmox.com/docs/user-management.html)
   on a dedicated test datastore or namespace. Give both the user and
   token the required role. Use an expiry and no pruning permission.
   Add a temporary PBS storage on PVE with that token and the verified pin.
2. Use a disposable CT with a single root volume and no host devices,
   bind mounts, hooks or production data. Record file checksums and a
   random marker. Check the target storage has space for a full restore.
3. Set the variables below on PVE. Save the exact archive volume ID from
   the listing and choose a new CT ID. Never restore over the source.

```bash
vzdump "$SOURCE_ID" --mode snapshot --storage "$TEST_STORE" --remove 0 --notification-mode none
pvesm list "$TEST_STORE" --vmid "$SOURCE_ID"
pvesh get /cluster/nextid --vmid "$RESTORE_ID"
pct restore "$RESTORE_ID" "$ARCHIVE" --storage "$RESTORE_STORAGE" \
    --unique 1 --hostname hs210-restore-test --onboot 0 --start 0
pct config "$RESTORE_ID"
```

4. Remove **all** network devices from the stopped restore. Check for
   hooks, host mounts, shared devices and raw LXC overrides. Do not boot
   until isolation is confirmed. Compare the test files and metadata,
   start the guest and verify PID 1 and the expected application state.
   Stop the copy afterwards.
5. On the HS-210 run `proxmox-backup-manager verify hs210 --read-threads 1 --verify-threads 1`
   against the new test datastore. Previously verified snapshots may be
   skipped. Confirm that your new snapshot was checked and the final task
   status is OK. Check `btrfs device stats /srv/pbs` separately.
6. Remove the temporary PVE storage and revoke the token and its ACLs.
   If keeping the backup for later use, review its group owner first.
   A direct test gives PVE temporary write access. For ongoing isolation,
   configure a separate pull on the NAS with read-only source access.

## Board checks and limits

Both SATA links, SMART, Ethernet, RTC time and alarm readback, thermal
sensors, USB host controllers, GPIO keys, power driver binding and
key-only root writes were checked. A small mirror scrub and direct reads
of both physical copies passed. Neither a full-disk failure nor a forced
watchdog reset was performed. Wake from power-off, actual AC recovery,
external USB media, SD cards and physical buttons still need bench testing.
QEMU checks code paths and the userland. It cannot certify the Kirkwood
peripherals, U-Boot environment or an individual NAS.

## Public recipe checks

The public sources were built separately with Debian's Linux 6.12.124
package. The following checks used disposable keys and synthetic devices.

* The Kirkwood build validated the ARM ABI, both uImage CRCs, device tree
  and required drivers. Two decompression tests stopped at kernel entry.
* On VersatilePB, a valid partition reached the new PID 1. Wrong UUID,
  wrong activation marker, old RAID metadata and a RAM-only build all
  allowed pinned root SSH and a write in RAM. A separate boot exercised
  the rescue address fallback with no DHCP server.
* The armel build ran an index test beyond 4 GiB, an atomic-counter test
  and API and web interface checks. The simulated installation used two
  sparse files with the published MBR layouts and both padded boot slots.
  Its generated initramfs started Debian from partition 3, found both
  mirror members, passed the root SSH write test and served the PBS web UI.
  QEMU used an ARM926 lab kernel and emulated storage and networking.
* With both data members withheld, systemd reached running state and
  root SSH remained writable. Both PBS units were skipped by their mount
  condition, and the empty underlying directory remained unused.

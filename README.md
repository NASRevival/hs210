**English** · [Deutsch](README.de.md)

# A second life for the QNAP HS-210

Can a fanless NAS with one ARM core and 512 MiB of RAM run Proxmox
Backup Server? We used one to back up a running Linux container,
restore it on a separate volume and start all five expected Docker
services with the network disconnected.

This is the experimental [NASRevival](https://github.com/NASRevival)
port for the **HS-210 with Marvell Kirkwood 88F6282**. It boots native
Debian 13 armel and PBS 4.2.15. The ARMv5TE CPU requires soft-float
binaries. The [DS213j](https://github.com/NASRevival/ds213j) uses a
different ABI, kernel, boot path and board controller.

## What we measured

| Real PVE container, 13.63 GiB root archive | Wall time | PBS throughput |
| --- | ---: | ---: |
| Live snapshot to the NAS | 28 min 57 s | 6.89 MiB/s of new data |
| Restore to another PVE container | 13 min 35 s | 17.26 MiB/s |
| Full PBS verification | 21 min 29 s | 10.48 MiB/s decoded |

The backup transferred 4.30 GiB of compressed root data. Before boot
we checked **222,696 original files** against the read-only snapshot.
[Read the test method, second workload and limits](TESTS.md).

## Start here

1. [Build the three components](BUILD.md) on an x86-64 Linux workstation.
   [PBS](pbs/README.md) supplies the API, proxy, manager, termproxy and
   web UI. [Debian](debian/README.md) supplies systemd, networking and
   key-only root SSH. The [kernel](kernel/README.md) includes its own
   rescue system.
2. [Read the installation and recovery guide](INSTALL.md) before touching
   a disk. It covers the serial console, two **blank replacement disks**,
   pinned SSH host keys, a real root write check and the U-Boot trial.
3. [Prove recovery](TESTS.md) with a disposable guest. Keep another
   verified backup throughout.

The first disk holds two boot slots and a separate 32 GiB ext4 system.
PBS uses Btrfs RAID1 across both disks. A failed first disk requires a
boot repair even when the data mirror is intact. The original bootloader
stays in flash. A persistent change to its environment still carries risk.

**Read before use.** The published clean-disk procedure adapts the layout
used in our lab. We have booted the native port on hardware. We have not
repeated a full conversion of a second factory unit using this guide.
There is no in-place QTS migration or unattended flash writer. Keep
original media offline and verify serial recovery first.

This is a source project. Build images locally because they contain unique
host keys. No default password, signing key, vendor firmware or personal
disk image is provided. Keep this experimental port on a trusted network.
The reference PBS version is pinned and needs a manual rebuild for fixes.
NASRevival is independent of QNAP and Proxmox.

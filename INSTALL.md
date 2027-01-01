[English](INSTALL.md) · [Deutsch](INSTALL.de.md) · [Build first](BUILD.md)

# Install on a Kirkwood HS-210 and keep a way back

This is a manual procedure for a technically experienced owner or an
authorized installation agent. **Read through recovery before you begin.**
The example targets two blank, equal-size 2 TB SATA disks with 512-byte
logical sectors. It creates a new DOS partition table on each disk.
Do not use these commands on a live QTS array, partially populated media,
another QNAP model or an existing NASRevival installation.

The board we ran had a stock U-Boot that could read raw sectors from
disk 0. We preserved U-Boot and the firmware, changed the environment
and booted our own kernel with an embedded SSH rescue system. That
machine was converted in stages. The public layout below uses **new,
fixed slots on empty replacement disks**. It deliberately omits the
earlier experimental network trigger. It has been checked on synthetic
disk files. The exact fresh-disk conversion and serial commands must
still be trialled on your hardware.

### How the lab unit got here

We first brought up Debian as a QTS chroot. That proved armel userspace
and key-only login while retaining the original SSH server. The QTS
kernel needed additional compatibility work. Native boot replaced that
intermediate stage. None of its QPKG scripts are needed in this build.

The original boot command copied only 2 MiB for its kernel. The combined
kernel, rescue system and device tree exceeded that window. We kept
U-Boot and made it read an image from SATA. During the first trial we
mapped a contiguous file on the original mirror to physical sectors and
verified both copies. An experimental ping trigger timed out. The
regular SATA boot entry worked and the initramfs deliberately stopped in
RAM when it found old MD metadata. After verifying writable SSH we
separated the old data array and reserved an unpartitioned region for
the boot images. The final system boots from ext4 without QTS.

Those physical offsets depended on the old disks and their allocation.
Moving a mapped file can invalidate the boot command. The new layout
starts with a reserved gap and fixed addresses, avoiding that fragile
intermediate step. The two procedures are incompatible. In particular,
do not apply this guide's U-Boot offsets to a converted lab machine.

## 1. Inventory, backup and recovery access

* Confirm the label, Marvell 88F6282, 512 MiB RAM, MAC, disk serials and
  bay order. Confirm an independent, restorable backup. Plan stable power.
* Establish an authorized UID 0 SSH session with QTS. Verify the SSH
  fingerprint through a trusted channel. Save two identical reads of
  every MTD region on the workstation. These files can contain credentials.
  Keep them encrypted and offline. Preserve all original disks as a set.
* Prepare [the HS-210 serial console](https://www.cyrius.com/tbm/debian/kirkwood/qnap/ts-219/serial/)
  at CN5, 3.3 V TTL, 115200 8N1. Verify the pinout on your board.
  Connect ground, RX and TX with the unit off. Leave VCC disconnected.
  Do not attach a conventional RS-232 port. UART1 is reserved for the PIC.
* Stop at the serial U-Boot prompt before relying on it. Capture
  `printenv`, the complete stock `bootcmd` and the output of `help`
  privately. Confirm `uart1`, `ide`, `iminfo`, `bootm`, `run`, `setenv`
  and `saveenv` exist. Verify the stock boot path and a known recovery
  route first. Keep original media offline when trying the new disks.
  Remote SSH alone cannot fix a bootloader that never enters Linux.

From the Linux workstation, keep the same Bash session and private
variables as [BUILD.md](BUILD.md). Use a previously verified SSH host alias.
The following six regions match our QTS unit. Compare the count, labels
and byte lengths to your own `/proc/mtd` before proceeding.

```bash
read -r -p 'Verified QTS SSH destination (user@host): ' QTS
qts=(ssh -T -o StrictHostKeyChecking=yes "$QTS")
"${qts[@]}" 'test "$(id -u)" = 0 && uname -a && cat /proc/mtd /proc/mdstat /proc/partitions'
mkdir -m 700 "$WORK/original"
"${qts[@]}" 'cat /proc/mtd' > "$WORK/original/mtd.txt"
for i in 0 1 2 3 4 5; do
    size=$(awk -v dev="mtd$i:" '$1 == dev {print $2}' "$WORK/original/mtd.txt")
    [[ $size =~ ^[0-9a-fA-F]+$ ]]
    for n in 1 2; do
        file="$WORK/original/mtd$i.$n"
        "${qts[@]}" "cat /dev/mtd$i" > "$file"
        test "$(stat -c %s "$file")" -eq "$((16#$size))"
    done
    cmp "$WORK/original/mtd$i.1" "$WORK/original/mtd$i.2"
done
(cd "$WORK/original" && sha256sum mtd*.1 > SHA256SUMS && sha256sum -c SHA256SUMS)
```

Check the backup offline and shut down QTS cleanly. Label the original
disks and keep both out of the system. Obtain specific approval for each
replacement disk before preparing it. Treat saving U-Boot variables as
a separate firmware configuration change.

## 2. Prepare the replacement disks

**Everything on both selected disks will be lost.** Use a Linux workstation
with automount disabled. Connect only the blank replacements and the
workstation system disk. Use persistent whole-disk IDs ending in the
expected serials and confirm their resolved names. Check that the adapter
reports the same logical sector size as direct SATA. Do not select any
disk with partitions, signatures, active holders, swap, mounts or data.
If the two disks cannot be identified uniquely, stop.

```bash
set -euo pipefail
lsblk -d -o NAME,MODEL,SERIAL,SIZE,LOG-SEC,PHY-SEC
ls -l /dev/disk/by-id/
read -r -p 'Blank bay 1 whole disk, full by-id path: ' FIRST
read -r -p 'Blank bay 2 whole disk, full by-id path: ' SECOND
test "$(realpath -e "$FIRST")" != "$(realpath -e "$SECOND")"
for disk in "$FIRST" "$SECOND"; do
    [[ $disk == /dev/disk/by-id/* && -b $disk ]]
    name=$(lsblk -dnro KNAME "$disk")
    test "$(lsblk -dnro TYPE "$disk")" = disk
    test "$(lsblk -nrpo NAME "$disk" | wc -l)" -eq 1
    mounts=$(lsblk -nrpo MOUNTPOINTS "$disk" | tr -d '[:space:]')
    holders=$(ls -A "/sys/class/block/$name/holders")
    test -z "$mounts" && test -z "$holders" || exit 1
    test "$(sudo blockdev --getss "$disk")" = 512
    sectors=$(sudo blockdev --getsz "$disk")
    (( sectors > 73400320 && sectors < 4294967296 ))
    signatures=$(sudo wipefs -n --noheadings -o TYPE "$disk")
    test -z "$signatures"
    lsblk -o NAME,MODEL,SERIAL,SIZE,TYPE,MOUNTPOINTS "$disk"
done
```

Check the displayed serials once more. Run the following only after all
checks succeeded. The two tables leave the first 2 GiB of bay 1 available
for the MBR and boot slots. Partition numbers 1 and 2 are intentionally
unused. Partition 3 in bay 1 is the 32 GiB ext4 system. Bay 1 partition 4
and bay 2 partition 3 hold the mirror. Both data members start at 34 GiB
to keep them equal in size on matching disks.

```bash
sudo sfdisk --no-act "$FIRST" < install/first.sfdisk
sudo sfdisk --no-act "$SECOND" < install/second.sfdisk
# Destructive boundary. Inspect both previews first.
sudo sfdisk "$FIRST" < install/first.sfdisk
sudo sfdisk "$SECOND" < install/second.sfdisk
sudo udevadm settle
sudo ./install/slots.py layout "$FIRST" "$SECOND"
sudo ./install/slots.py empty "$FIRST"
SYS="${FIRST}-part3"
DATA1="${FIRST}-part4"
DATA2="${SECOND}-part3"
for part in "$SYS" "$DATA1" "$DATA2"; do
    test -b "$part"
    signatures=$(sudo wipefs -n --noheadings -o TYPE "$part")
    test -z "$signatures"
done
sudo mkfs.ext4 -L HS210-SYSTEM -U "$ROOT_UUID" "$SYS"
sudo mkfs.btrfs -K -L HS210-PBS -U "$PBS_UUID" -d raid1 -m raid1 \
    -s 4096 --csum crc32c "$DATA1" "$DATA2"
sudo udevadm settle
test "$(sudo blkid -p -s UUID -o value "$SYS")" = "$ROOT_UUID"
for part in "$DATA1" "$DATA2"; do
    test "$(sudo blkid -p -s UUID -o value "$part")" = "$PBS_UUID"
done
```

Use a trusted workstation with filesystem tools compatible with Debian 13
and Linux 6.12. If your adapter lacks partition links, stop and establish
the mapping by serial and start sector. Never guess a drive letter.
Do not use force options to get past an unexpected signature.

## 3. Stage Debian and verify boot sectors

Use only the trusted output from your own build. Check the activation
marker, SSH key and permissions before unmounting. If staging fails, fix
the cause and use a clean target. Do not activate a partial tree.

```bash
mkdir -m 700 "$WORK/system"
sudo mount -t ext4 -o nodev,nosuid,noexec "$SYS" "$WORK/system"
sudo ./install/stage-root "$WORK/system" "$ROOT_UUID" "$PBS_UUID" "$WORK/debian" "$PUB"
sudo cat "$WORK/system/.qpkg/NASRevival/native/etc/hs210-native-enabled"
sudo umount "$WORK/system"
sudo e2fsck -fn "$SYS"
```

The embedded recovery shell and Debian each have key-only UID 0 SSH.
The helper writes the marker last and marks the empty underlying
`/srv/pbs` immutable so that a missing mirror cannot silently fill ext4.
Keep the entire unpartitioned boot gap reserved for this installation.

| Image | First LBA | Length in 512-byte sectors | Byte offset |
| --- | ---: | ---: | ---: |
| RAM rescue | 0x300000 | 0x6000 | 1536 MiB |
| Debian autoboot | 0x310000 | 0x6000 | 1568 MiB |

Recheck disk IDs, table, empty slots and the private manifest **in the
same session**. The following two writes affect only the first disk.
They are for this fresh layout only. Never copy offsets to an existing NAS.

```bash
(cd "$WORK/slots" && sha256sum -c SHA256SUMS)
sudo ./install/slots.py layout "$FIRST" "$SECOND"
sudo ./install/slots.py empty "$FIRST"
sudo dd if="$WORK/slots/rescue.slot" of="$FIRST" bs=512 seek=$((0x300000)) \
    conv=notrunc,fsync status=none
sudo dd if="$WORK/slots/autoboot.slot" of="$FIRST" bs=512 seek=$((0x310000)) \
    conv=notrunc,fsync status=none
sudo blockdev --flushbufs "$FIRST"
sudo ./install/slots.py verify "$FIRST" "$WORK/slots"
sudo ./install/slots.py layout "$FIRST" "$SECOND"
```

Disconnect cleanly. Install the system disk in bay 1 and the other disk
in bay 2. Connect serial and a trusted isolated LAN, then interrupt the
stock countdown. Never let QTS initialize the replacement disks.

## 4. Trial boot over the serial console

The commands below are for the observed Marvell U-Boot syntax. Verify
the addresses and commands against your own board. Use **one command at
a time**, without saving. The first command is from the tested QNAP
startup sequence. The image is read into RAM at 64 MiB. Its header
specifies the load and entry address at 32 MiB. Stop immediately on any
read, device, model, checksum or memory error. Never boot stale RAM.

```text
uart1 0x68
ide reset
ide device 0
ide read 0x04000000 0x300000 0x6000
iminfo 0x04000000
bootm 0x04000000
```

Require the complete sector count and valid header and payload CRCs before
`bootm`. Check the MAC in your DHCP lease list or use the chosen fallback.
In the original workstation shell, verify the host pin, UID and root write.

```bash
read -r -p 'Rescue IPv4 address: ' ADDRESS
./install/check-ssh rescue "$ADDRESS" "$KEY" "$WORK/rescue/known_hosts"
```

Require `rescue ROOT_WRITE_OK`. On the rescue console inspect
`lsblk` and `blkid -p /dev/sda3`. Reboot cleanly, interrupt U-Boot and
repeat the trial with the second slot.

```text
uart1 0x68
ide reset
ide device 0
ide read 0x04000000 0x310000 0x6000
iminfo 0x04000000
bootm 0x04000000
```

Check for the Debian pin. DHCP may issue a new address.

```bash
read -r -p 'Debian IPv4 address: ' ADDRESS
./install/check-ssh native "$ADDRESS" "$KEY" "$WORK/debian/known_hosts"
ssh -F /dev/null -p 2222 -o HostKeyAlias=hs210-native \
    -o UserKnownHostsFile="$WORK/debian/known_hosts" -o StrictHostKeyChecking=yes \
    -o IdentitiesOnly=yes -i "$KEY" "root@$ADDRESS"
```

If the console shows that the autoboot image selected rescue, use
`./install/check-ssh rescue "$ADDRESS" "$KEY" "$WORK/auto/known_hosts"`.
Check the UUID, absence of MD metadata, root path and marker. Never
disable host key checking. If the kernel fails before initializing SSH,
return to the independent RAM slot via the serial console.

## 5. Verify the mirror and PBS before saving anything

Require `native ROOT_WRITE_OK`. Run the following in the native root shell.

```sh
hs210-status
findmnt /
findmnt /srv/pbs
mountpoint -q /srv/pbs
btrfs filesystem show /srv/pbs
btrfs filesystem df /srv/pbs
btrfs device stats /srv/pbs
systemctl is-active proxmox-backup proxmox-backup-proxy
proxmox-backup-manager datastore list
openssl x509 -in /etc/proxmox-backup/proxy.pem -noout -fingerprint -sha256
```

Confirm the two expected members, correct Btrfs filesystem UUID and RAID1
for data and metadata. Require the system profile to be mirrored too.
Stop on missing members, device errors, failed services or a wrong clock.
Only on a new, empty, correctly mounted mirror create the datastore once.

```sh
mountpoint -q /srv/pbs && test "$(findmnt -rn -o FSTYPE /srv/pbs)" = btrfs &&
    test ! -e /srv/pbs/hs210 &&
    proxmox-backup-manager datastore create hs210 /srv/pbs/hs210
proxmox-backup-manager datastore list
```

For the web UI set a unique local password interactively with
`passwd root` in the verified Debian shell. The SSH daemon continues to
require keys. Visit `https://<nas-address>:8007/` and check the certificate
fingerprint before using `root@pam`. Keep the service off the public
internet. [Run a real restore](TESTS.md) before relying on the system.

## 6. Persistence and recovery

The native OS boots without writing a firmware image to flash.
**Saving the environment changes flash.** Keep the original boot command
and MTD copies off the NAS. Stay at the serial console and only persist
settings after both manual boot paths, writable SSH and PBS are proven.
Use clean shutdowns or reboots and interrupt U-Boot each time.

For a loader with the verified `run` semantics, define these variables
in RAM. Check first that their names are unused. Test each variable
and confirm that a failing command stops the sequence.

```text
setenv hsinit uart1 0x68
setenv hsreset ide reset
setenv hsfirst ide device 0
setenv hsread ide read 0x04000000 0x310000 0x6000
setenv hscheck iminfo 0x04000000
setenv hsgo bootm 0x04000000
setenv bootcmd run hsinit hsreset hsfirst hsread hscheck hsgo
printenv
run bootcmd
```

An unsaved environment disappears on reset. Confirm another clean Debian
boot, reboot, interrupt the loader and re-enter the same definitions.
Compare `printenv` to the saved stock environment. With permission to
persist, use `saveenv` once **instead of** the final `run bootcmd` and
check the write result. Never write a borrowed environment dump. If
your firmware cannot save safely, stay with manual boot. Reboot under
serial observation, recheck both SSH and the data mount, and retain the
recovery materials.

* **Damaged normal slot** — interrupt the loader and repeat the RAM slot
  commands in step 4. A bad image may stop at U-Boot. There is no automatic
  network or QTS fallback.
* **Missing or corrupt OS disk** — repair or replace bay 1 using the offline
  build and your deployment record. Preserve surviving mirror members.
  Never run the fresh formatting steps on a surviving backup disk.
* **Return to QTS** — power off cleanly and reinstall the original disks in
  their original order. Restore only the recorded original boot settings
  on the same board at the serial console. Test in RAM before saving.
  Do not start a QTS setup wizard over the Debian disks.
* **Broken U-Boot or flash** — stop. Serial recovery presumes a working
  loader. Seek board-specific hardware recovery. See the [QNAP Kirkwood
  U-Boot notes](https://cyrius.com/debian/kirkwood/qnap/ts-219/uboot/)
  for background. Their stock image addresses differ from this layout.

# QNAP HS-210 kernel and RAM rescue

Use this directory on a Linux build host. It produces a legacy ARM uImage for a **QNAP HS-210 with a Marvell Kirkwood 88F6282 and 512 MiB RAM**. The kernel, embedded Debian armel rescue system and appended device tree travel together. The default image starts key-only root SSH in RAM. The optional autoboot image checks an existing Debian installation and falls back to the same RAM rescue if a preflight check fails.

The build runs locally and never connects to a NAS. No target disk, bootloader dump, original firmware, private login key or prebuilt project image is required. The boot layout below describes an existing installation. This directory has no flash writer, disk installer or U-Boot environment editor.

## Build the toolchain

Use a Linux x86-64 host with Docker Engine, Python 3.9 or later, OpenSSH and several GiB of free space. Run these commands from the directory containing this README. The first step needs access to Debian packages and the public Debian container image. Subsequent builds disable container networking. Use a fresh private output path outside the checkout for each build.

```sh
umask 077
WORK=$(mktemp -d "$HOME/hs210-private.XXXXXXXX")
docker build --build-arg BUILD_UID="$(id -u)" -t nasrevival-hs210-builder:local .
./build --help
```

The Dockerfile installs Debian trixie Linux 6.12 sources, the ARM cross compiler, Device Tree Compiler, U-Boot tools, QEMU, OpenSSH, Dropbear, cpio and ext4 utilities. It extracts the armel packages for the guest separately. The kernel compiler uses the ARM EABI with the Feroceon configuration. Checks require ARMv5TE, little endian and the soft-float ABI. The initramfs programs come from Debian **armel**.

Set `--jobs` from 1 to 12, default 4. Docker and make use the same limit. The wrapper runs as the calling UID and GID, with a read-only source mount and no device passthrough. For non-default UIDs, build the container with the UID of the account running the wrapper.

## Test a clean checkout

Start with the argument checks. These run without Docker or SSH.

```sh
python3 -B tests/test_inputs.py
```

For the full build and boot tests, run the following command.

```sh
./build --self-test --out "$WORK/test" --jobs 4
```

This creates disposable identities, builds the HS-210 kernel and exercises the real ARM decompressor under QEMU twice. It then builds a separate VersatilePB test kernel to run the armel initramfs. All disks in this test are regular files in the new output directory. QEMU opens them in snapshot mode. SSH forwarding stays on the loopback interface inside the isolated container.

The expected cases are `good`, `wrong-marker`, `wrong-uuid`, `raid`, `ram` and `fallback`. The good fixture checks PID 1, the root bind mount, moved virtual filesystems and a temporary write. Each refusal must start SSH in RAM and accept a disposable login with the expected host key. The RAM-only case must skip disk inspection even with a valid root present. The fallback case checks the guest console for the configured static address with DHCPv4 unavailable. Inspect `fixture/*.log` on failure. Never deploy `test-only.uImage`.

## Build a rescue image for one device

Set `MAC` to the factory Ethernet address printed on your NAS. Supply exactly one plain OpenSSH Ed25519 **public** key. The wrapper strips its comment. The private login key remains on the SSH client.

```sh
read -r -p 'Factory Ethernet MAC: ' MAC
PUB="$HOME/.ssh/id_ed25519.pub"
./build --out "$WORK/rescue" --authorized-key "$PUB" --mac "$MAC"
```

The build produces `hs210-rescue.uImage`. DHCP runs on eth0 and retries indefinitely. For a known free address on an isolated recovery LAN, add `--fallback "$CIDR"` where `CIDR` is an IPv4 host address with prefix length. If the initial DHCP attempts fail, the fallback sets only the local address and subnet. There is no automatic reboot timer. The compatibility command `confirm-boot` records a flag in RAM.

The image disables the board PIC watchdog by sending byte 0x67 to ttyS1 at 19200 8N1. A failure to send this byte is reported on the console. The separate Orion watchdog driver is built in. UART0 is the console at 115200 8N1. The Linux command line is compiled in, so changing U-Boot boot arguments cannot convert an autoboot image into a RAM-only image.

### Connect after a rescue boot

Each new output directory gets a fresh Dropbear Ed25519 host key and a matching `known_hosts` file. Keep the whole directory private. The uImage, CPIO, kernel and intermediate files contain that key. The rescue host key is independent from the installed Debian system. Use the pin from whichever image actually entered rescue.

```sh
OUT="$WORK/rescue"
cat "$OUT/fingerprint"
read -r -p 'Rescue IPv4 address: ' ADDRESS
ssh -F /dev/null -p 2222 -o HostKeyAlias=hs210-rescue \
  -o UserKnownHostsFile="$OUT/known_hosts" -o GlobalKnownHostsFile=/dev/null -o StrictHostKeyChecking=yes \
  -o IdentitiesOnly=yes -i "${PUB%.pub}" "root@$ADDRESS"
```

Password authentication and SSH port forwarding are disabled. Keep this recovery shell on a trusted LAN.

## Enable the installed Debian root

Only use autoboot after independently checking the disk layout and the Debian installation. In a trusted rescue shell, read the partition metadata with these commands.

```sh
/sbin/blkid -p /dev/sda3
/sbin/mdadm --examine /dev/sda3
```

Confirm ext4, no MD superblock and an unused partition. Check that the **filesystem UUID** belongs to the intended installation. Avoid the partition UUID, an MD UUID or the PBS filesystem UUID. The expected root directory relative to this ext4 filesystem is `/.qpkg/NASRevival/native`. It must have an executable `/sbin/init`, a working `/bin/sh`, real `dev`, `sys`, `run` and `proc` directories, and an `etc/hs210-native-enabled` file containing exactly `hs210-native-v1` with at most one final newline. The installation process should create this marker last. The script runs the installed shell during validation. Only use trusted media.

Back on the build host, supply the confirmed UUID.

```sh
read -r -p 'Installed ext4 filesystem UUID: ' ROOT_UUID
./build --out "$WORK/auto" --authorized-key "$PUB" --mac "$MAC" --root-uuid "$ROOT_UUID"
```

The output is `hs210-autoboot.uImage`. Its initramfs waits up to 25 seconds for sda3. It rejects active holders, MD metadata, ambiguous filesystem probes, wrong filesystem types and UUID mismatches. It first mounts ext4 read-only with journal replay disabled. If the root layout passes, it remounts via a fresh read-write mount, rechecks the installation after journal replay, bind-mounts the Debian subdirectory, moves sys, dev, run and proc, and hands PID 1 to the installed init. This second mount can write to the system disk.

A failed preflight falls back to RAM SSH with `$WORK/auto/known_hosts`. A kernel hang, watchdog reset, or failure after the final handoff needs a separate recovery path. Keep a working rescue image and a tested serial recovery option. Neither image automatically assembles MD arrays or configures PBS storage. Btrfs RAID1 belongs on separate PBS data partitions. The root stays on ext4.

## Verify the result

Every build checks the archive contents, embedded CPIO, device tree, CPU ABI, kernel symbols, legacy magic, both U-Boot CRCs, image lengths and RAM bounds. QEMU loads the raw payload and the legacy uImage separately. Both runs must reproduce the exact uncompressed kernel at 0x00008000 and pass the unmodified DTB in r2. VersatilePB supplies an ARMv5TE CPU and RAM. It cannot verify the Kirkwood peripherals, PIC, disk wiring or the actual bootloader.

```sh
OUT="$WORK/auto"   # or "$WORK/rescue"
(cd "$OUT" && sha256sum -c SHA256SUMS)
cat "$OUT/header.txt" "$OUT/drivers.log"
docker run --rm --network none -v "$OUT:/board:ro" nasrevival-hs210-builder:local \
  bash -ec 'mkimage -l /board/*.uImage'
```

The build also preserves `rescue.cpio.gz`, `hs210.dtb`, `config-embedded`, `arm-abi.txt`, `decompress.log`, `decompression-uimage.log`, `armel-packages.sha256` and `builder-packages.tsv`. The uncompressed initramfs embedded in Linux includes the kernel's initial device-node archive ahead of the rescue CPIO.

The original board build used Linux 6.12.121. The clean public build was checked with Debian Linux 6.12.124 using the same board options. Treat any rebuilt kernel as a new candidate until it passes a recovery boot on the target.

To repeat a toolchain version, retain the trusted local Docker image and its image ID. Pass a local tag or ID with `--image`. A fresh Debian build may use newer 6.12 patches and package versions. The wrapper fixes archive timestamps and sorts entries. Host key generation deliberately changes the output bytes on every fresh build.

### Compatibility with the deployed boot layout

| Item | Value |
|---|---|
| U-Boot format | Legacy Linux ARM kernel, outer compression `none` |
| Payload | XZ self-decompressing zImage, built-in initramfs, appended DTB |
| U-Boot source address in RAM | `0x04000000` |
| Load address and entry | `0x02000000` |
| Rescue slot on disk 1 | LBA `0x300000` |
| Autoboot slot on disk 1 | LBA `0x310000` |
| Read length per slot | `0x6000` sectors of 512 bytes, 12 MiB |
| Original flash kernel partition | 2 MiB |

Every uImage must fit one 12 MiB slot. Each output file is unpadded. The LBAs above apply **only** to the fresh-disk layout in [the slot checker](../install/slots.py). They can overlap data on stock or previously provisioned disks. Older layouts with smaller slots require independent validation. Neither image belongs in the 2 MiB flash partition.

Once both images exist, the following optional command verifies their headers and creates two zero-padded **files** with checksums. It leaves all disks untouched.

```sh
python3 ../install/slots.py pack "$WORK/rescue/hs210-rescue.uImage" \
  "$WORK/auto/hs210-autoboot.uImage" "$WORK/slots"
(cd "$WORK/slots" && sha256sum -c SHA256SUMS)
```

With a complete image already loaded into RAM at the source address, the tested legacy loader accepts `iminfo 0x04000000` followed by `bootm 0x04000000` after verification. Validate the entire transfer against the build's SHA-256 and length before booting. CRC checks detect corruption and provide no authentication. No persistent environment change is required for a one-time console boot.

## Board configuration and limits

The board profile starts from `arch/arm/boot/dts/marvell/kirkwood-ts219-6282.dts` in the Debian Linux source. It sets the HS-210 compatible string, UART aliases and supplied Ethernet MAC. The SPI controller and MTD remain disabled. The checks cover two SATA ports with PHYs, Marvell Ethernet and MDIO at PHY address 0, the S35390A RTC, Kirkwood thermal monitor, PCIe, Orion EHCI, xHCI PCI, USB storage and UAS, poweroff, GPIO and watchdog drivers. The SD reader uses the USB path on the [documented HS-210 board](https://www.ixbt.com/storage/qnap-hs-210.shtml). The SoC SDIO node stays disabled. Test card detection with media inserted. VFAT is present, exFAT is disabled.

Btrfs includes POSIX ACLs, CRC32C, zstd, LZO and zlib. ARM uses 4 KiB pages. Linux 6.12 warns about Btrfs logical metadata addresses at 10 TiB and reaches a 32-bit page-cache limit at 16 TiB. See `fs/btrfs/messages.h` and `fs/btrfs/volumes.c` inside the builder. Keep the system and data layouts separate, monitor memory and maintain independent backups.

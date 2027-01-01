#!/bin/sh
set -eu
umask 077
cd /board
export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf-
export KBUILD_BUILD_TIMESTAMP='Thu Jan  1 00:00:00 UTC 1970' KBUILD_BUILD_USER=builder KBUILD_BUILD_HOST=versatile KBUILD_BUILD_VERSION=1
mkdir -p build
out="$PWD"
cd /opt/linux
build_kernel() { make -s -j"$JOBS" O="$out/build" "$@"; }
build_kernel versatile_defconfig
scripts/config --file "$out/build/.config" \
    --set-str CMDLINE "" -d DEBUG_LL -d DEBUG_USER -d DEBUG_KERNEL -d DEBUG_FS \
    -d DRM -d FB -d SOUND -d MODULES -d MTD -d JFFS2_FS -d CRAMFS -d ROMFS_FS \
    -d MINIX_FS -d NFS_FS -d NFSD -d SERIAL_8250 -d EXT2_FS -d MMC -d SPI \
    -d WLAN -d WIRELESS -d INPUT_KEYBOARD -d INPUT_MOUSE -d VT -d NEW_LEDS \
    -e PCI -e PCI_VERSATILE -e VIRTIO_MENU -e VIRTIO_PCI -e VIRTIO_PCI_LEGACY \
    -e VIRTIO_BLK -e SCSI -e BLK_DEV_SD -e SCSI_LOWLEVEL -e SCSI_SYM53C8XX_2 \
    -e SCSI_VIRTIO -e HW_RANDOM -e HW_RANDOM_VIRTIO -e VIRTIO_NET \
    -e NET -e INET -e PACKET -e UNIX -e IPV6 -e SMC91X -d IP_PNP \
    -e DEVTMPFS -e DEVTMPFS_MOUNT -e TMPFS -e TMPFS_POSIX_ACL -e EXT4_FS -e EXT4_FS_POSIX_ACL \
    -e BLK_DEV_INITRD -e RD_GZIP -e SERIAL_AMBA_PL011 -e SERIAL_AMBA_PL011_CONSOLE \
    -e POSIX_MQUEUE -e CGROUPS -e INOTIFY_USER -e FANOTIFY -e FHANDLE -e AUTOFS_FS \
    -e SECCOMP -e SECCOMP_FILTER -e NAMESPACES -e BINFMT_SCRIPT -e CONFIGFS_FS
build_kernel olddefconfig
cp "$out/build/.config" "$out/qemu.config"
grep -E 'VERSATILE|PCI=|SMC91X|VIRTIO|SCSI_SYM|EXT4_FS=|PL011|INITRD|RD_GZIP|CPU_ARM926|ARCH_MULTI' "$out/qemu.config"
build_kernel zImage arm/versatile-pb.dtb
cp "$out/build/arch/arm/boot/zImage" "$out/build/arch/arm/boot/dts/arm/versatile-pb.dtb" "$out/"
cd "$out"

#!/bin/bash
set -euo pipefail
umask 077
export ARCH=arm CROSS_COMPILE=arm-linux-gnueabihf- KBUILD_OUTPUT=/board/obj
export KBUILD_BUILD_USER=hs210 KBUILD_BUILD_HOST=builder KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='2026-12-31 00:00:00 +0000' SOURCE_DATE_EPOCH=1798675200
cd /board
if [[ "$SELF_TEST" == 1 ]]; then
    ssh-keygen -q -t ed25519 -C fixture -N '' -f /tmp/test-login
    cp /tmp/test-login.pub authorized_keys
fi
bash /src/scripts/initramfs.sh
cp /armel/SHA256SUMS armel-packages.sha256
dpkg-query -W > builder-packages.tsv
bash /src/scripts/configure.sh
cd /opt/linux
release=$(make -s kernelversion)
make -s -j"$JOBS" zImage marvell/kirkwood-ts219-6282.dtb
cd /board
src=/board/rescue.cpio.gz
base=obj/arch/arm/boot/dts/marvell/kirkwood-ts219-6282.dtb
dt=hs210.dtb
gzip -t "$src"
gzip -dc "$src" | cpio -it --quiet | sed 's,^\./,,' > files.txt
for name in init bin/sh sbin/dropbear root/.ssh/authorized_keys etc/dropbear/key bin/confirm-boot bin/stty sbin/blkid bin/switch_root; do
    grep -qxF "$name" files.txt || { echo "missing $name"; exit 1; }
done
gzip -dc "$src" | cpio --quiet -i --to-stdout init > checked-init
grep -q 'qnap,hs-210' checked-init
grep -q 'ttyS1' checked-init
cp "$base" "$dt"
p=/ocp@f1000000
port=$p/ethernet-controller@72000/ethernet0-port@0
phy=$p/mdio-bus@72004/ethernet-phy@X
fdtput -ts "$dt" / model "QNAP HS-210 (88F6282)"
fdtput -ts "$dt" / compatible qnap,hs-210 qnap,ts219 marvell,kirkwood
fdtput -ts "$dt" /aliases serial0 $p/serial@12000
fdtput -ts "$dt" /aliases serial1 $p/serial@12100
fdtput -ts "$dt" /aliases ethernet0 "$port"
IFS=: read -ra octets <<<"$MAC"
fdtput -tbx "$dt" "$port" local-mac-address "${octets[@]}"
fdtput -ts "$dt" "$p/spi@10600" status disabled
[[ "$(fdtget "$dt" / compatible)" == "qnap,hs-210 qnap,ts219 marvell,kirkwood" ]]
[[ "$(fdtget -tx "$dt" /memory reg)" == "0 20000000" ]]
[[ "$(fdtget -tx "$dt" $p/sata@80000 nr-ports)" == 2 ]]
for node in sata@80000 serial@12000 serial@12100 ethernet-controller@72000 mdio-bus@72004; do
    [[ "$(fdtget "$dt" "$p/$node" status)" == okay ]]
done
[[ "$(fdtget "$dt" /aliases serial1)" == "$p/serial@12100" ]]
[[ "$(fdtget "$dt" "$p/poweroff@12100" compatible)" == qnap,power-off ]]
[[ "$(fdtget -tx "$dt" "$phy" reg)" == 0 ]]
[[ "$(fdtget -tx "$dt" "$phy" phandle)" == "$(fdtget -tx "$dt" "$port" phy-handle)" ]]
obj/usr/gen_init_cpio -t "$SOURCE_DATE_EPOCH" /opt/linux/usr/default_cpio_list > /board/embedded.cpio
gzip -dc "$src" >> /board/embedded.cpio
cd /opt/linux
scripts/config --file /board/obj/.config --set-str INITRAMFS_SOURCE /board/embedded.cpio -e INITRAMFS_COMPRESSION_NONE -e INITRAMFS_FORCE
make -s olddefconfig
make -s -j"$JOBS" zImage
cd /board
cmp embedded.cpio obj/usr/initramfs_inc_data
cp obj/.config config-embedded
for opt in \
    BTRFS_FS BTRFS_FS_POSIX_ACL CRYPTO_CRC32C LIBCRC32C CRYPTO_XXHASH CRYPTO_SHA256 \
    CRYPTO_BLAKE2B ZSTD_COMPRESS ZSTD_DECOMPRESS LZO_COMPRESS LZO_DECOMPRESS ZLIB_INFLATE \
    ZLIB_DEFLATE KIRKWOOD_THERMAL THERMAL_HWMON RTC_DRV_S35390A I2C_MV64XXX ORION_WATCHDOG \
    PCI_MVEBU USB_XHCI_PCI USB_EHCI_HCD_ORION USB_STORAGE USB_UAS ARM_APPENDED_DTB CMDLINE_FORCE \
    INITRAMFS_FORCE INITRAMFS_COMPRESSION_NONE KERNEL_XZ CPU_FEROCEON AEABI KUSER_HELPERS \
    BLK_DEV_MD MD_RAID1 EXT4_FS SATA_MV BLK_DEV_SD BLK_DEV_LOOP MVMDIO MV643XX_ETH MARVELL_PHY \
    POWER_RESET POWER_RESET_QNAP SERIAL_8250_CONSOLE SERIAL_OF_PLATFORM DEVTMPFS CGROUPS \
    INOTIFY_USER SIGNALFD TIMERFD EPOLL UNIX SYSFS PROC_FS FHANDLE AUTOFS_FS BPF_SYSCALL \
    SECCOMP_FILTER TMPFS TMPFS_XATTR TMPFS_POSIX_ACL; do
    grep -qx "CONFIG_$opt=y" config-embedded || { echo "missing $opt"; exit 1; }
done
for opt in MTD MD_AUTODETECT ARM_ATAG_DTB_COMPAT; do
    grep -qx "# CONFIG_$opt is not set" config-embedded || { echo "unexpected $opt"; exit 1; }
done
arm-linux-gnueabihf-readelf -hA obj/vmlinux > arm-abi.txt
grep -q 'Tag_CPU_arch: v5TE' arm-abi.txt
grep -q 'little endian' arm-abi.txt
grep -q 'soft-float ABI' arm-abi.txt
cp obj/arch/arm/boot/zImage embedded.zImage
cat embedded.zImage "$dt" > embedded.zImage.dtb
mkimage -A arm -O linux -T kernel -C none -a 0x02000000 -e 0x02000000 \
      -n "HS210 Linux $release Btrfs" -d embedded.zImage.dtb candidate.uImage
mkimage -l candidate.uImage > header.txt
python3 /src/scripts/verify.py embedded.zImage "$dt" candidate.uImage
python3 /src/scripts/check-drivers.py candidate.uImage | tee drivers.log
timeout 60s python3 /src/scripts/check-decompress.py candidate.uImage | tee decompress.log
timeout 60s python3 /src/scripts/check-decompress.py candidate.uImage --uimage | tee decompression-uimage.log
image=hs210-rescue.uImage
if [[ -n "$ROOT_UUID" ]]; then image=hs210-autoboot.uImage; fi
if [[ "$SELF_TEST" == 1 ]]; then image=test-only.uImage; fi
mv candidate.uImage "$image"
sha256sum "$image" rescue.cpio.gz known_hosts hs210.dtb config-embedded > SHA256SUMS
sha256sum -c SHA256SUMS
cat fingerprint SHA256SUMS
if [[ "$SELF_TEST" == 1 ]]; then
    unset KBUILD_OUTPUT
    bash /src/tests/qemu-kernel.sh
    bash /src/tests/run.sh
fi

#!/bin/bash
set -euo pipefail
umask 077
cd /board
cpio_file=${1:-rescue.cpio.gz}
root=$(mktemp -d)
deps=/armel/tree
if [[ ! -s hostkey ]]; then dropbearkey -t ed25519 -f hostkey >/dev/null; fi
dropbearkey -y -f hostkey | awk '/^ssh-ed25519 / {print "hs210-rescue",$1,$2}' > known_hosts
test -s known_hosts
ssh-keygen -lf known_hosts > fingerprint
ssh-keygen -lf authorized_keys >/dev/null
cd "$root"
mkdir -p etc/dropbear root/.ssh lib bin sbin usr/bin usr/sbin dev proc sys run tmp mnt var etc/mdadm
ln -s /run var/run
ln -s /proc/mounts etc/mtab
chmod 1777 tmp
chmod 755 . bin sbin lib etc usr usr/bin usr/sbin dev proc sys run var mnt
install -m 755 "$deps"/usr/bin/busybox bin/
for a in $(qemu-arm -cpu arm926 bin/busybox --list); do [[ $a == busybox ]] || ln -s busybox "bin/$a"; done
install -m 755 "$deps"/usr/sbin/{dropbear,mdadm,kexec,blkid} sbin/
install -m 755 "$deps"/usr/bin/{strace,lsblk} usr/bin/
cp -L "$deps"/usr/lib/arm-linux-gnueabi/{ld-linux.so.3,libtomcrypt.so.1,libtommath.so.1,libcrypt.so.1,libz.so.1,libc.so.6,libgcc_s.so.1,libm.so.6} lib/
cp -L "$deps"/usr/lib/arm-linux-gnueabi/{libgmp.so.10,libcap.so.2,libblkid.so.1,libmount.so.1,libudev.so.1,libsmartcols.so.1,libtinfo.so.6,libselinux.so.1,libpcre2-8.so.0} lib/
for p in sbin/{dropbear,mdadm,kexec,blkid} usr/bin/{strace,lsblk}; do
    qemu-arm -cpu arm926 -L . lib/ld-linux.so.3 --list "./$p" >/dev/null
done
echo 'root:x:0:0:root:/root:/bin/sh' >etc/passwd
echo 'root:*:20000:0:99999:7:::' >etc/shadow
echo 'root:x:0:' >etc/group
echo /bin/sh >etc/shells
echo '127.0.0.1 localhost hs210-rescue' >etc/hosts
echo 'AUTO -all' >etc/mdadm/mdadm.conf
touch etc/resolv.conf
install -m 600 /board/authorized_keys root/.ssh/authorized_keys
install -m 600 /board/hostkey etc/dropbear/key
install -m 755 /src/initramfs/{init,lease} .
install -m 755 /src/initramfs/confirm-boot bin/
install -m 755 /src/initramfs/network sbin/rescue-network
printf '%s\n' "$ROOT_UUID" >etc/root-uuid
printf '%s\n' "$MAC" >etc/board-mac
printf '%s\n' "$FALLBACK" >etc/fallback
printf '%s\n' 'export PATH=/bin:/sbin:/usr/bin:/usr/sbin' 'echo "RAM rescue. No automatic reboot."' >root/.profile
find . -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
find . -print0 | LC_ALL=C sort -z | cpio --quiet --null --reproducible --owner=0:0 -o -H newc | gzip -6n >"/board/$cpio_file"
gzip -t "/board/$cpio_file"

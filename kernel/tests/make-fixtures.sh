#!/bin/bash
set -euo pipefail
umask 077
cd /board
mkdir fixture
root=fixture/tree/.qpkg/NASRevival/native
mkdir -p "$root"/{etc,usr/bin,usr/sbin,sys,dev,proc,run}
ln -sfn usr/sbin "$root/sbin"
ln -sfn usr/bin "$root/bin"
ln -sfn busybox "$root/bin/sh"
gzip -dc rescue.cpio.gz | cpio -i --to-stdout bin/busybox >"$root/bin/busybox"
test -s "$root/bin/busybox"
chmod 755 "$root/bin/busybox"
echo "must stay hidden" >fixture/tree/outside
cat > "$root/sbin/init" <<'GUEST'
#!/bin/sh
set -e
echo "NEW_ROOT PID=$$"
test "$$" = 1
test -c /dev/console
test -e /sys/class/net/eth0
test -r /proc/cmdline
test -e /etc/hs210-native-enabled
test ! -e /outside
test ! -e /md
if /bin/busybox pidof udhcpc dropbear; then echo STALE_SERVICE; exit 1; fi
/bin/busybox cat /proc/mounts
/bin/busybox grep -q '^tmpfs /run tmpfs .*size=49152k' /proc/mounts
if /bin/busybox grep -q ' /md ' /proc/mounts; then exit 1; fi
echo 'test' >/new-file
/bin/busybox grep '^test$' /new-file
echo NATIVE_AUTOBOOT_OK
/bin/busybox reboot -f
GUEST
chmod 755 "$root/sbin/init"
for name in good wrong-marker wrong-uuid raid; do
    uuid=$ROOT_UUID
    if [[ $name == wrong-uuid ]]; then uuid=$(python3 -c 'import uuid; print(uuid.uuid4())'); fi
    echo hs210-native-v1 >"$root/etc/hs210-native-enabled"
    if [[ $name == wrong-marker ]]; then echo >>"$root/etc/hs210-native-enabled"; fi
    mke2fs -q -t ext4 -F -U "$uuid" -d fixture/tree "fixture/$name.part" 24M
    python3 - "$name" <<'PY'
import sys,struct,pathlib
name=sys.argv[1]
src=pathlib.Path('fixture',name+'.part').read_bytes()
mbr=bytearray(512)
struct.pack_into('<B3xB3xII',mbr,446+32,0,0x83,2048,65536)
mbr[510:]=b'\x55\xaa'
with open('fixture/'+name+'.img','wb') as d:
    d.write(mbr)
    d.seek(1048576)
    d.write(src)
    d.truncate(33*1024*1024)
    if name=='raid':
        # Simulated v1.0 RAID signature in the tail beyond the ext4 test volume.
        sb=bytearray(4096)
        struct.pack_into('<II',sb,0,0xa92b4efc,1)
        sb[16:32]=b'ram-only-test-12'
        struct.pack_into('<IIQII',sb,72,1,0,49152,0,2)
        struct.pack_into('<QQQ',sb,128,0,65520,65520)
        struct.pack_into('<I',sb,220,2)
        struct.pack_into('<HH',sb,256,0,1)
        csum=sum(struct.unpack('<65I',sb[:260]))
        struct.pack_into('<I',sb,216,((csum&0xffffffff)+(csum>>32))&0xffffffff)
        d.seek(1048576+65520*512)
        d.write(sb)
PY
done

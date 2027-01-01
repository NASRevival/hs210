#!/bin/bash
# Keep the virtual link up, but supply no DHCPv4 service.
set -euo pipefail
umask 077
cd /board
[[ $SELF_TEST == 1 ]]
ROOT_UUID='' FALLBACK=192.0.2.3/24 bash /src/scripts/initramfs.sh fixture/fallback.cpio.gz
log=fixture/fallback.log
timeout 60s qemu-system-arm -M versatilepb -cpu arm926 -m 256M -display none \
    -serial stdio -monitor none -no-reboot -audio none -kernel zImage -dtb versatile-pb.dtb \
    -initrd fixture/fallback.cpio.gz -device virtio-rng-pci \
    -append 'console=ttyAMA0,115200 rdinit=/init panic=1 raid=noautodetect' \
    -netdev user,id=n0,restrict=on,ipv4=off,ipv6=on \
    -net nic,model=smc91c111,netdev=n0 >"$log" 2>&1 &
guest=$!
for _ in {1..50}; do
    if grep -q 'HS210 static fallback' "$log" 2>/dev/null; then break; fi
    if ! kill -0 "$guest" 2>/dev/null; then break; fi
    sleep 1
done
kill "$guest" 2>/dev/null || :
wait "$guest" 2>/dev/null || :
tail -12 "$log"
grep -qF 'HS210 static fallback 192.0.2.3/24' "$log"
echo 'PASS fallback'

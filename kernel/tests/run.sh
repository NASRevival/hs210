#!/bin/bash
# Test only the synthetic fixtures in the isolated container.
set -euo pipefail
umask 077
cd /board
[[ $SELF_TEST == 1 && -s /tmp/test-login && -n "$ROOT_UUID" ]]
bash /src/tests/make-fixtures.sh
ROOT_UUID='' bash /src/scripts/initramfs.sh fixture/ram.cpio.gz
sha256sum -c SHA256SUMS
guest=
cleanup() {
    if [[ -n $guest ]]; then
        kill "$guest" 2>/dev/null || :
        wait "$guest" 2>/dev/null || :
        guest=
    fi
}
trap cleanup EXIT
ssh_cmd=(ssh -F /dev/null -i /tmp/test-login -o BatchMode=yes -o IdentitiesOnly=yes
         -o ConnectTimeout=3 -o StrictHostKeyChecking=yes -o HostKeyAlias=hs210-rescue
         -o UserKnownHostsFile=/board/known_hosts -p 2222 root@127.0.0.1)
run_case() {
    local name=$1 disk=$1 initrd=rescue.cpio.gz log="fixture/$1.log"
    if [[ "$name" == ram ]]; then initrd=fixture/ram.cpio.gz; disk=good; fi
    echo "Testing $name"
    timeout 60s qemu-system-arm -M versatilepb -cpu arm926 -m 256M -display none \
        -serial stdio -monitor none -no-reboot -audio none -kernel zImage -dtb versatile-pb.dtb \
        -initrd "$initrd" -device virtio-rng-pci \
        -append 'console=ttyAMA0,115200 rdinit=/init panic=1 raid=noautodetect' \
        -netdev user,id=n0,restrict=on,hostfwd=tcp:127.0.0.1:2222-:2222 \
        -net nic,model=smc91c111,netdev=n0 \
        -drive "if=none,id=disk,file=fixture/$disk.img,format=raw,snapshot=on" \
        -device virtio-blk-pci,drive=disk >"$log" 2>&1 &
    guest=$!
    for _ in {1..40}; do
        if grep -Eq 'Not backgrounding|NATIVE_AUTOBOOT_OK' "$log" 2>/dev/null; then break; fi
        if ! kill -0 "$guest" 2>/dev/null; then break; fi
        sleep 1
    done
    tail -14 "$log"
    case "$name" in
      good)
        grep -q NATIVE_AUTOBOOT_OK "$log"
        if grep -Eq 'udhcpc|Dropbear|HS210 RESCUE' "$log"; then exit 1; fi ;;
      wrong-uuid) grep -q 'RESCUE: wrong UUID' "$log" ;;
      wrong-marker) grep -q 'RESCUE: marker, init or root layout' "$log" ;;
      raid) grep -q 'RESCUE: MD metadata' "$log" ;;
      ram)
        grep -q 'RESCUE: RAM-only' "$log"
        if grep -q 'HS210 checking' "$log"; then exit 1; fi ;;
    esac
    if [[ "$name" != good ]]; then
        for _ in {1..8}; do
            if "${ssh_cmd[@]}" true 2>/dev/null; then break; fi
            sleep 1
        done
        "${ssh_cmd[@]}" 'sh -se' <<'GUEST'
test "$(id -u)" = 0
if grep -Eq 'vda| /md | /newroot ' /proc/mounts; then exit 1; fi
grep -q '^rootfs / rootfs rw' /proc/mounts
grep -q ' /run tmpfs .*size=49152k' /proc/mounts
test "$(cat /sys/class/net/eth0/address)" = "$(cat /etc/board-mac)"
echo ok > /root/readback
grep -qx ok /root/readback
echo RAM_SSH_OK
GUEST
    fi
    cleanup
    echo "PASS $name"
}
for name in good wrong-marker wrong-uuid raid ram; do run_case "$name"; done
bash /src/tests/static.sh
sha256sum -c SHA256SUMS
echo 'PASS all synthetic cases. Never deploy test-only.uImage.'

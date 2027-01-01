#!/usr/bin/env python3
"""Check a fresh HS-210 layout and stage two legacy images. Disks open read-only."""
import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import stat
import struct
import zlib

SECTOR = 512
COUNT = 0x6000
SLOTS = {"rescue": 0x300000, "autoboot": 0x310000}
ROOT = 4194304
DATA = ROOT + 32 * 1024**3 // SECTOR


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_mbr(disk, role):
    if stat.S_ISBLK(os.fstat(disk.fileno()).st_mode):
        sector, = struct.unpack("I", fcntl.ioctl(disk, 0x1268, bytes(4)))  # BLKSSZGET
        require(sector == SECTOR, "need 512-byte logical sectors")
    size = disk.seek(0, os.SEEK_END)
    require(size % SECTOR == 0 and size <= 2**32 * SECTOR, "invalid MBR disk size")
    disk.seek(0)
    mbr = disk.read(SECTOR)
    require(mbr[510:] == b"\x55\xaa", "missing MBR")
    require(disk.read(8) != b"EFI PART", "unexpected GPT header")
    disk.seek(-SECTOR, os.SEEK_END)
    require(disk.read(8) != b"EFI PART", "unexpected backup GPT header")
    entries = [mbr[i:i+16] for i in range(446, 510, 16)]
    data_idx = 3 if role == "first" else 2
    for i, record in enumerate(entries):
        if i == data_idx or (role == "first" and i == 2):
            start, length = struct.unpack_from("<II", record, 8)
            require(record[4] == 0x83, "expected Linux partition")
            if i == data_idx:
                require(start == DATA and length >= 2**21, "wrong or undersized data partition")
                require(start + length <= size // SECTOR, "partition extends past disk")
            else:
                require((start, length) == (ROOT, DATA - ROOT), "wrong root layout")
        else:
            require(record == bytes(16), "unexpected partition, use only the fresh-disk layout")


def pack(path):
    require(path.is_file() and 128 <= path.stat().st_size <= COUNT * SECTOR, "invalid image size")
    raw = path.read_bytes()
    h, data = raw[:64], raw[64:]
    magic, hcrc, _, n, load, entry, crc, osid, arch, kind, comp, _ = struct.unpack(">7I4B32s", h)
    require((magic, osid, arch, kind, comp) == (0x27051956, 5, 2, 2, 0), "need a legacy Linux ARM kernel")
    require(load == entry == 0x02000000, "unexpected kernel load/entry address")
    require(hcrc == zlib.crc32(h[:4] + bytes(4) + h[8:]), "header CRC mismatch")
    require(n == len(data) and crc == zlib.crc32(data), "payload size or CRC mismatch")
    require(data[36:40] == struct.pack("<I", 0x016F2818), "missing ARM zImage")
    require(b"qnap,hs-210\0" in data or b"qnap,hs210\0" in data, "missing HS-210 device tree")
    return raw.ljust(COUNT * SECTOR, b"\0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    stage = commands.add_parser("pack", help="create a new private directory with padded slot files")
    stage.add_argument("rescue", type=Path)
    stage.add_argument("autoboot", type=Path)
    stage.add_argument("out", type=Path)
    layout = commands.add_parser("layout", help="check the two MBRs")
    layout.add_argument("first", type=Path)
    layout.add_argument("second", type=Path)
    for action in ("empty", "verify"):
        sub = commands.add_parser(action, help="check first-disk boot areas before or after writing")
        sub.add_argument("first", type=Path)
        if action == "verify":
            sub.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.action == "pack":
        os.umask(0o077)
        images = {name: pack(getattr(args, name)) for name in SLOTS}
        require(images["rescue"] != images["autoboot"], "identical kernels")
        args.out.mkdir(mode=0o700)
        with (args.out / "SHA256SUMS").open("x") as sums:
            for name, blob in images.items():
                filename = name + ".slot"
                with (args.out / filename).open("xb") as f:
                    f.write(blob)
                print(hashlib.sha256(blob).hexdigest(), filename, sep="  ", file=sums)
        return
    with args.first.open("rb") as first:
        check_mbr(first, "first")
        if args.action == "layout":
            require(not args.first.samefile(args.second), "identical disks")
            with args.second.open("rb") as second:
                check_mbr(second, "second")
            print("Fresh two-disk layout OK")
            return
        for name, lba in SLOTS.items():
            first.seek(lba * SECTOR)
            expected = bytes(COUNT * SECTOR)
            if args.action == "verify":
                expected = (args.out / (name + ".slot")).read_bytes()
            require(len(expected) == COUNT * SECTOR, "wrong slot size")
            require(first.read(len(expected)) == expected, name + " slot mismatch")
            print(f"{name} LBA {lba:#x}, {COUNT:#x} sectors OK")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Refusing layout or image: {exc}")

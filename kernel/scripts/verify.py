#!/usr/bin/env python3
"""Check legacy kernel image bounds and CRCs, ARM zImage plus exact appended DTB."""
import struct
import sys
import zlib
from pathlib import Path

z, dt, blob = [Path(p).read_bytes() for p in sys.argv[1:]]
header, payload = blob[:64], blob[64:]
magic, hcrc, stamp, size, load, entry, crc, os_, arch, kind, comp, name = struct.unpack(
    ">7I4B32s", header
)
assert magic == 0x27051956 and (os_, arch, kind, comp) == (5, 2, 2, 0)
assert zlib.crc32(header[:4] + bytes(4) + header[8:]) == hcrc
assert zlib.crc32(payload) == crc and len(payload) == size
assert payload == z + dt
assert struct.unpack_from("<I", z, 0x24)[0] == 0x016F2818
assert struct.unpack_from(">II", dt) == (0xD00DFEED, len(dt))
assert load == entry == 0x02000000
assert 0x04000000 + len(blob) < 0x20000000
assert load + size + 0x100000 < 0x04000000
img = Path("/board/obj/arch/arm/boot/Image").read_bytes()
assert len(img) + 0x8000 < load
assert Path("/board/embedded.cpio").read_bytes() in img
print(f"Verified embedded cpio, full file CRC32 {zlib.crc32(blob):08x}")
print(f"Verified {name.rstrip(bytes(1)).decode()} ({len(blob)} bytes), ARM zImage + DTB, both CRCs and RAM layout")

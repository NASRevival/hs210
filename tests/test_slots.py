"""Use two regular sparse files. No privileges or real drives required."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

INSTALL = Path(__file__).resolve().parents[1] / "install"
sys.path.insert(0, str(INSTALL))
import slots


def demo_kernel(tag):
    data = bytes(36) + struct.pack("<I", 0x016F2818) + bytes(60) + tag + b"qnap,hs-210\0"
    fields = [0x27051956, 0, 0, len(data), 0x02000000, 0x02000000,
              zlib.crc32(data), 5, 2, 2, 0, b"synthetic test"]
    header = struct.Struct(">7I4B32s")
    fields[1] = zlib.crc32(header.pack(*fields))
    return header.pack(*fields) + data


class SlotTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.work = Path(d.name)

    def cli(self, *args, fail=False):
        result = subprocess.run([sys.executable, INSTALL / "slots.py", *args],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, int(fail), result.stderr)
        if fail:
            self.assertIn("Refusing", result.stderr)

    def disk(self, role):
        target = self.work / role
        with target.open("xb") as f:
            f.truncate(2_000_398_934_016)
        subprocess.run(["sfdisk", "--quiet", target], check=True,
                       input=(INSTALL / (role + ".sfdisk")).read_bytes())
        subprocess.run(["sfdisk", "--verify", target], stdout=subprocess.PIPE, check=True)
        return target

    def test_round_trip(self):
        first, second = self.disk("first"), self.disk("second")
        self.cli("layout", first, second)
        self.cli("layout", second, first, fail=True)
        self.cli("layout", first, first, fail=True)
        self.cli("empty", first)
        out = self.work / "slots"
        a, b = self.work / "a", self.work / "b"
        a.write_bytes(demo_kernel(b"rescue"))
        b.write_bytes(demo_kernel(b"normal"))
        self.cli("pack", a, a, out, fail=True)
        self.cli("pack", a, b, out)
        self.cli("verify", first, out, fail=True)
        with first.open("r+b") as f:
            for name, lba in slots.SLOTS.items():
                f.seek(lba * 512)
                f.write((out / (name + ".slot")).read_bytes())
            self.cli("verify", first, out)
            self.cli("empty", first, fail=True)
            f.seek(slots.SLOTS["autoboot"] * 512 + 57)
            f.write(b"!")
            f.flush()
            self.cli("verify", first, out, fail=True)
            f.seek(446 + 8)
            f.write(struct.pack("<II", 20, slots.ROOT))
            f.flush()
            self.cli("layout", first, second, fail=True)

    def test_reject_invalid_images(self):
        data = demo_kernel(b"test")
        path = self.work / "invalid"
        for payload in [data[:-1], data + b"x", bytes(64) + data[64:],
                        data[:70] + b"!" + data[71:], data[:9] + b"!" + data[10:]]:
            path.write_bytes(payload)
            with self.assertRaises(ValueError):
                slots.pack(path)
        with path.open("wb") as file:
            file.truncate(12 * 1024**2 + 1)
        with self.assertRaises(ValueError):
            slots.pack(path)


if __name__ == "__main__":
    unittest.main()

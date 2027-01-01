"""Input checks only. Generates a synthetic public-key record, no private keys."""
import base64
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

VALIDATE = Path(__file__).resolve().parents[1] / "validate.py"


class InputChecks(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.pub = Path(work.name) / "key.pub"
        self.out = self.pub.with_name("authorized_keys")
        wire = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + os.urandom(32)
        self.key = b"ssh-ed25519 " + base64.b64encode(wire)
        self.pub.write_bytes(self.key + b" remove-this-comment\n")

    def check(self, valid, **options):
        result = subprocess.run([sys.executable, VALIDATE, self.pub, self.out],
                                capture_output=True, env=options, text=True)
        self.assertEqual(result.returncode == 0, valid, result.stderr)

    def test_one_public_key(self):
        self.check(True)
        self.assertEqual(self.out.read_bytes(), self.key + b"\n")
        for bad in (b"", b"not a key", b"restrict " + self.key, self.key + b"\n" + self.key):
            self.pub.write_bytes(bad)
            self.check(False)

    def test_settings(self):
        self.check(True, IP_CIDR="192.0.2.15/24", GATEWAY="192.0.2.2", DNS="192.0.2.3",
                   TIME_ZONE="UTC", POWER_MAC="02:00:00:00:00:01", PBS_UUID=str(uuid.uuid4()))
        self.check(False, IP_CIDR="192.0.2.15/24")
        self.check(False, IP_CIDR="192.0.2.15/24", GATEWAY="198.51.100.1", DNS="192.0.2.3")
        self.check(False, IP_CIDR="192.0.2.255/24", GATEWAY="192.0.2.1", DNS="192.0.2.3")
        self.check(False, IP_CIDR="192.0.2.15/24", GATEWAY="192.0.2.1", DNS="invalid")
        self.check(False, POWER_MAC="ff:ff:ff:ff:ff:ff")
        self.check(False, PBS_UUID="wrong")
        self.check(False, TIME_ZONE="../../invalid")


if __name__ == "__main__":
    unittest.main()

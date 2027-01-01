#!/usr/bin/env python3
"""Exercise the CLI without starting containers or handling login secrets."""
import base64
import contextlib
import io
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

BUILD = Path(__file__).resolve().parents[1] / 'build'


class Inputs(unittest.TestCase):
    def setUp(self):
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name) / 'board'
        self.pub = self.out.parent / 'test.pub'
        self.mac = '02:' + os.urandom(5).hex(':')
        blob = b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20' + os.urandom(32)
        self.key = b'ssh-ed25519 ' + base64.b64encode(blob)
        self.pub.write_bytes(self.key + b' discarded-comment\n')
        self.base = ['--authorized-key', str(self.pub), '--mac', self.mac]

    def invoke(self, *args, status=2):
        argv = [str(BUILD), '--out', str(self.out), *self.base, *args]
        with patch.object(sys, 'argv', argv), patch('subprocess.call', return_value=0) as run:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                runpy.run_path(str(BUILD), run_name='__main__')
        self.assertEqual(exc.exception.code, status)
        if status:
            run.assert_not_called()
            return
        return run.call_args[0][0]

    def test_rescue_default(self):
        args = self.invoke(status=0)
        self.assertIn('ROOT_UUID=', args)
        self.assertIn('FALLBACK=', args)
        self.assertIn('--network', args)
        self.assertIn('none', args)
        self.assertEqual((self.out / 'authorized_keys').read_bytes(), self.key + b'\n')
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o700)

    def test_auto(self):
        root = str(uuid.uuid4())
        args = self.invoke('--root-uuid', root, '--fallback', '192.0.2.3/24', status=0)
        self.assertIn('ROOT_UUID=' + root, args)
        self.assertIn('FALLBACK=192.0.2.3/24', args)

    def test_refusals(self):
        for args in [('--root-uuid', 'not-an-uuid'), ('--root-uuid', str(uuid.UUID(int=0))),
                     ('--mac', 'ff:ff:ff:ff:ff:ff'), ('--mac', 'none'), ('--jobs', '0'),
                     ('--fallback', '192.0.2.255/24'), ('--fallback', '127.0.0.1/8'), ('--self-test',)]:
            with self.subTest(args=args):
                self.invoke(*args)
        for bad in [b'', b'not-a-public-key', b'ssh-ed25519 invalid', self.key + b'\n' + self.key]:
            self.pub.write_bytes(bad)
            self.invoke()
        self.assertFalse(self.out.exists())

    def test_never_overwrite(self):
        self.out.mkdir()
        self.invoke()
        self.assertEqual(list(self.out.iterdir()), [])


if __name__ == '__main__':
    unittest.main()

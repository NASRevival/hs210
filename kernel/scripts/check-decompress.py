#!/usr/bin/env python3
"""Exercise the actual ARM decompressor under QEMU. This machine cannot boot Kirkwood Linux."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import socket
import sys

base = Path('/board')
image = (base/'obj/arch/arm/boot/Image').read_bytes()
candidate = Path(sys.argv[1])
payload = candidate.read_bytes()[64:]
dtb = (base/'hs210.dtb').read_bytes()
with tempfile.TemporaryDirectory() as work:
    src = Path(work, 'kernel')
    out = Path(work, 'Image')
    src.write_bytes(payload)
    boot = ['-kernel', str(candidate)] if '--uimage' in sys.argv else [
        '-device', f'loader,file={src},addr=0x02000000,cpu-num=0,force-raw=on'
    ]
    # ARM926 and VersatilePB supply ARMv5TE and low RAM only.
    with subprocess.Popen([
        'qemu-system-arm', '-M', 'versatilepb', '-cpu', 'arm926', '-m', '256M',
        '-audio', 'none', '-nodefaults', '-display', 'none', '-nic', 'none', '-monitor', 'none', '-serial', 'none',
        '-S', '-gdb', f'unix:{work}/gdb,server=on,wait=off', '-qmp', 'stdio', *boot
    ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as qemu:
        def cmd(name, **args):
            qemu.stdin.write(json.dumps(dict(execute=name, arguments=args))+'\n')
            qemu.stdin.flush()
            while True:
                result = json.loads(qemu.stdout.readline())
                if 'error' in result:
                    raise RuntimeError(result['error'])
                if 'return' in result:
                    return result['return']
        try:
            assert 'QMP' in json.loads(qemu.stdout.readline())
            cmd('qmp_capabilities')
            with socket.socket(socket.AF_UNIX) as debug:
                debug.settimeout(25)
                debug.connect(f'{work}/gdb')
                def send(packet):
                    debug.sendall(b'$'+packet+b'#'+('%02x' % (sum(packet) & 255)).encode())
                    assert debug.recv(1) == b'+'
                    reply = b''
                    while b'#' not in reply:
                        reply += debug.recv(1)
                    debug.recv(2)
                    debug.sendall(b'+')
                    return reply
                assert send(b'Z1,8000,4') == b'$OK#'
                assert send(b'c').startswith((b'$T05',b'$S05'))
                cmd('pmemsave', val=0x8000, size=len(image), filename=str(out))
                regs = cmd('human-monitor-command', **{'command-line':'info registers'})
                print(regs.split('PSR=')[0])
                assert 'R15=00008000' in regs
                assert out.read_bytes() == image, 'ARM boot decompression mismatch'
                print(f'ARMv5TE XZ decompression at 0x02000000 -> 0x00008000 matches Image ({len(image)} bytes, SHA256 {hashlib.sha256(image).hexdigest()})')
                addr = 0x2000000 + len(payload) - len(dtb)
                assert f'R02={addr:08x}' in regs
                cmd('pmemsave', val=addr, size=len(dtb), filename=str(out))
                assert out.read_bytes() == dtb
                print(f'DTB unchanged at {addr:#010x}. No Kirkwood peripherals, U-Boot or OS startup tested.')
        finally:
            qemu.terminate()

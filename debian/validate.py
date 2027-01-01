"""Reject multi-key input, options, private keys and malformed network values."""
import base64
import ipaddress
import os
from pathlib import Path
import re
import sys
import uuid


def require(condition, message):
    if not condition:
        raise SystemExit(message)


key = Path(sys.argv[1])
require(key.stat().st_size <= 8192, "Expected one Ed25519 public key")
lines = key.read_bytes().splitlines()
require(len(lines) == 1, "Expected one Ed25519 public key")
parts = lines[0].split()
require(len(parts) >= 2 and parts[0] == b"ssh-ed25519", "Expected an unprefixed ssh-ed25519 public key")
try:
    payload = base64.b64decode(parts[1], validate=True)
except ValueError:
    raise SystemExit("Invalid public key encoding")
require(len(payload) == 51 and payload.startswith(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"),
        "Invalid Ed25519 public key")

env = os.environ
if any(env.get(k) for k in ("IP_CIDR", "GATEWAY", "DNS")):
    require(all(env.get(k) for k in ("IP_CIDR", "GATEWAY", "DNS")), "Set IP_CIDR, GATEWAY and DNS together")
    try:
        address = ipaddress.IPv4Interface(env["IP_CIDR"])
        gateway = ipaddress.IPv4Address(env["GATEWAY"])
        dns = ipaddress.IPv4Address(env["DNS"])
    except ValueError:
        raise SystemExit("Invalid static IPv4 settings")
    for value in (address.ip, gateway, dns):
        require(not (value.is_multicast or value.is_unspecified or value.is_reserved),
                "Expected a unicast IPv4 address")
    network = address.network
    require(str(address) == env["IP_CIDR"] and gateway in network and address.ip != gateway,
            "Expected a distinct on-link gateway and IPv4 address/prefix")
    if network.prefixlen < 31:
        for value in (address.ip, gateway):
            require(value not in (network.network_address, network.broadcast_address),
                    "The local address and gateway must be usable host addresses")
if env.get("POWER_MAC"):
    mac = env["POWER_MAC"]
    require(re.fullmatch(r"(?:[a-f0-9]{2}:){5}[a-f0-9]{2}", mac)
            and not int(mac[:2], 16) & 1 and int(mac.replace(":", ""), 16), "Invalid lowercase unicast POWER_MAC")
if env.get("PBS_UUID"):
    try:
        fsid = uuid.UUID(env["PBS_UUID"])
    except ValueError:
        raise SystemExit("Invalid Btrfs PBS_UUID")
    require(str(fsid) == env["PBS_UUID"] and fsid.int,
            "Invalid lowercase Btrfs PBS_UUID")
zone = env.get("TIME_ZONE", "UTC")
require(re.fullmatch(r"[a-zA-Z0-9_+/-]+", zone) and not zone.startswith("/"), "Invalid TIME_ZONE")

if len(sys.argv) > 2:
    Path(sys.argv[2]).write_bytes(b" ".join(parts[:2]) + b"\n")

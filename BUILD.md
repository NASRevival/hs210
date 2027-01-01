[Overview](README.md) · [Deutsch](INSTALL.de.md) · [Installation](INSTALL.md)

# Build a personalized HS-210 system

Use Bash on a trusted x86-64 Linux workstation with Git, Python 3.9+,
OpenSSH, Docker Engine with BuildKit, GNU coreutils, tar, patch, util-linux,
fdisk, e2fsprogs and btrfs-progs. Allow tens of GiB of working space.
The Docker and package steps need internet access. Neither the host
disks nor the NAS are passed through to the build containers.

Use a new private workspace. Keep this shell open through the installation.
The commands use a new Ed25519 login identity. Protect it with a passphrase
and load it into your local SSH agent for the non-interactive login checks.
An existing dedicated key on the workstation also works. Give only the
public half to the builders.

```bash
set -euo pipefail
umask 077
WORK=$(mktemp -d "$HOME/hs210-private.XXXXXXXX")
KEY="$WORK/admin"
ssh-keygen -t ed25519 -C hs210-admin -f "$KEY"
ssh-add "$KEY"
PUB="$KEY.pub"
read -r -p 'Factory MAC, lower-case and colon-separated: ' MAC
ROOT_UUID=$(python3 -c 'import uuid; print(uuid.uuid4())')
PBS_UUID=$(python3 -c 'import uuid; print(uuid.uuid4())')
printf '%s\n' "$ROOT_UUID" > "$WORK/ext4.uuid"
printf '%s\n' "$PBS_UUID" > "$WORK/btrfs.uuid"
printf 'Keep this directory private: %s\n' "$WORK"
```

These **new** UUIDs are for two blank replacement disks. For an existing
installation use the verified filesystem UUIDs in every build instead.
A wrong root UUID selects rescue. A wrong data UUID prevents PBS startup.
Reusing an identity on two simultaneously attached filesystems is unsafe.

## 1. Check out the sources

Clone the three projects side by side in an empty source directory.
The two companion revisions select the ARMv5TE soft-float build.
All subsequent workstation commands start in the HS-210 checkout.

```bash
git clone https://github.com/NASRevival/hs210.git
git clone https://github.com/NASRevival/proxmox-backup.git
git clone https://github.com/NASRevival/backup-builder.git
git -C proxmox-backup checkout --detach da3a5b29bcc85940a7333ed1b62967661b89c209
git -C backup-builder checkout --detach f2d2a1157102dd74df4b54aeafb3574986645579
cd hs210
git rev-parse HEAD > "$WORK/board-source.txt"
./tests/check
```

## 2. Build the backup server and Debian

```bash
./pbs/build "$WORK/pbs"
(cd "$WORK/pbs" && sha256sum -c hs210-pbs-armel.tar.gz.sha256)
PBS_TARBALL="$WORK/pbs/hs210-pbs-armel.tar.gz" PBS_UUID="$PBS_UUID" \
    ./debian/build "$PUB" "$WORK/debian"
./debian/test "$WORK/debian"
./tests/stage-fixture
(cd "$WORK/debian" && sha256sum -c SHA256SUMS)
```

The [PBS build](pbs/README.md) includes the web UI, a terminal proxy,
ARM tests and the matching userspace libraries. The [Debian builder](debian/README.md)
boots an ARM926 guest to configure the filesystem. Its test uses a
throwaway login in a copy. Check that the guest boots systemd and accepts
a root write. A test failure blocks installation.

The default uses DHCP, UTC and no automatic power changes. For an isolated
LAN with no DHCP see the static address settings in the Debian guide and
the rescue fallback option below. Only after verifying the board and MAC,
setting `POWER_MAC="$MAC"` on the **Debian build command** opts into the
board power command and Wake-on-LAN request. Physical wake is unverified.

## 3. Build two independent SATA images

```bash
docker build --build-arg BUILD_UID="$(id -u)" -t nasrevival-hs210-builder:local kernel
./kernel/build --self-test --out "$WORK/kernel-test"
./kernel/build --out "$WORK/rescue" --authorized-key "$PUB" --mac "$MAC"
./kernel/build --out "$WORK/auto" --authorized-key "$PUB" --mac "$MAC" \
    --root-uuid "$ROOT_UUID"
for d in rescue auto; do (cd "$WORK/$d" && sha256sum -c SHA256SUMS); done
./install/slots.py pack "$WORK/rescue/hs210-rescue.uImage" \
    "$WORK/auto/hs210-autoboot.uImage" "$WORK/slots"
(cd "$WORK/slots" && sha256sum -c SHA256SUMS)
```

Each kernel includes its own RAM rescue system. For static recovery add
`--fallback "$CIDR"` to **both personalized** kernel builds with an
unused local IPv4 address and prefix. The [kernel guide](kernel/README.md)
explains the device tree, hardware checks and QEMU coverage. The self-test
image has a disposable login and must never be installed.

| Private output in WORK | Intended use |
| --- | --- |
| `slots/rescue.slot` | Always enter RAM rescue |
| `slots/autoboot.slot` | Boot the selected root, or rescue if validation fails |
| `debian/debian13-hs210.tar.gz` | Trusted root archive, still missing the activation marker |
| `rescue/known_hosts`, `auto/known_hosts`, `debian/known_hosts` | Three different pins for the three possible SSH servers |
| `pbs/sources.txt`, manifests and checksums | Save with the private deployment record |

Versions from Debian and Proxmox package repositories can change.
Record the build logs and package lists. Rebuild and rerun the tests after
a toolchain or packaging change. The board build only supplies sources
and recipes. Never upload the generated directory to GitHub.

## 4. Check the combined handoff before installation

```bash
./debian/test "$WORK/debian" "$WORK/auto" "$WORK/slots"
./debian/test "$WORK/debian" --missing-mirror
```

This last test builds two disposable sparse disk files inside an isolated
container. It uses the installation partition tables, checks both boot
slots byte for byte and creates a 32 GiB ext4 system and two 1 GiB Btrfs
members. The sparse files require a filesystem supporting large files.
QEMU loads the generated autoboot initramfs with a VersatilePB test
kernel. Its virtual disk names are vda and vdb. The test checks a
systemd boot from vda3, pinned SSH, a root write, RAID1 on vda4 and vdb3,
the PBS services and the web interface. Require
`HS210_DUAL_DISK_HANDOFF_OK` before [moving to the hardware](INSTALL.md).
U-Boot and the actual Kirkwood hardware remain separate bench tests.

The second command boots the test copy without either data member.
Require `HS210_MISSING_SAFE`. Root SSH must work, both PBS units must
remain inactive and the empty underlying mountpoint must stay empty.

The earlier `tests/stage-fixture` check exercises the marker and
installer rejection paths with fake mount and filesystem attribute
queries. It does not change host disk metadata.

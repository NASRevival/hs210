# Native Debian 13 armel for the QNAP HS-210

Build a private root filesystem for one HS-210. It runs systemd on the ARMv5TE CPU, provides
key-only root SSH on TCP 2222, and can load the native [PBS overlay](../pbs/). The [board
kernel and rescue initramfs](../kernel/) are separate builds.

**Keep the output directory off Git and private.** Every build generates a new Ed25519 host
key inside the archive. Give the builder only your administrator's public key. Retain the
matching client private key on the workstation. Never share a personalized rootfs between
machines.

## Standalone build

Use a Linux x86-64 workstation with Bash, Python 3, GNU coreutils, Docker Engine with
BuildKit, and access to Debian package mirrors. Allow several GiB for the Docker build cache
and temporary disk images. The builder compiles an ARM926 test kernel with up to eight jobs.
It does not need privileged containers, host binfmt registration, access to host block
devices or a running NAS.

Run these examples from the repository root. Choose a new output directory for each build.
The first example needs no PBS sources.

```sh
private=$(mktemp -d)
admin="$HOME/.ssh/id_ed25519.pub"
./debian/build "$admin" "$private/debian"
./debian/test "$private/debian"
```

The public key must be one plain OpenSSH Ed25519 line. The builder drops the comment and
rejects key options, additional keys and private key input. All account passwords remain
locked. The default configuration uses DHCP and UTC. It leaves board-specific power recovery
disabled and does not add a storage mount.

### Build with PBS and an existing Btrfs mirror

First build the [native PBS payload](../pbs/README.md). Use its trusted tarball and the
filesystem UUID shared by the two Btrfs members. The UUID of the ext4 system partition
belongs to the kernel build.

```sh
# Set these variables to the local public key, artifact and Btrfs filesystem UUID.
PBS_TARBALL="${payload:?path to hs210-pbs-armel.tar.gz}" \
PBS_UUID="${mirror_uuid:?lowercase Btrfs UUID}" \
./debian/build "$admin" "$private/with-pbs"
./debian/test "$private/with-pbs"
```

The builder extracts the native payload, installs dependencies from Debian and supplies the
API, proxy and runtime tmpfs units. Supplying the payload alone is useful for a smoke test
with no datastore. Only set the following optional environment variables for the target
installation.

| Input | Effect |
| --- | --- |
| `IP_CIDR`, `GATEWAY`, `DNS` | Set all three for static IPv4. Use an address with prefix, an on-link gateway and one DNS address. Leave all unset for DHCP. |
| `TIME_ZONE` | IANA time zone for local display. The hardware clock stays on UTC. |
| `POWER_MAC` | Lowercase MAC address of eth0 on the specific HS-210. Enables the model- and MAC-gated PIC power-recovery request and Wake-on-LAN. |
| `PBS_TARBALL` | Locally built, trusted native armel overlay. Never supply an untrusted archive. |
| `PBS_UUID` | Adds the UUID-based Btrfs mount at `/srv/pbs`. A configured PBS installation will skip both daemons if the mount is missing at startup. |

## Build process and output

The Dockerfile compiles a **lab-only** Versatile PB kernel from Debian Linux 6.12 sources.
The first debootstrap stage verifies the Debian trixie release signature and downloads
packages. The builder keeps only the downloaded package records in the temporary index to
reduce memory use and emulation time. The second stage runs under an emulated ARM926 with
the network disabled. It installs the packages, checks dpkg and APT, removes
machine-specific state and exports the filesystem. Only the final offline packaging step
receives the public key and optional PBS payload. This is a rebuild recipe using current
trixie packages. Package revisions and generated keys can differ between builds.

* `debian13-hs210.tar.gz` contains the root filesystem and its private Dropbear key.
* `known_hosts` pins the generated public host key under the alias `hs210-native`. The
  rescue environment has a separate key.
* `packages.tsv` lists Debian packages, architectures and versions. The optional PBS overlay
  is outside dpkg.
* `stage.log` records the emulated package installation. `SHA256SUMS` covers the rootfs,
  host pin and package inventory.

Verify with `(cd "$private/with-pbs" && sha256sum -c SHA256SUMS)`. A failed run can leave
intermediate files. Use a new private directory on retry.

## Testing

Run `python3 -B debian/tests/test_inputs.py` from the repository root to check input
validation without Docker or an SSH key.

`./debian/test OUTPUT` uses the builder image created by the build and installs Btrfs tools
in a separate test image. Its network-isolated container boots the archive from a temporary
ext4 file with the same subdirectory bind mount used on the HS-210. It substitutes a
disposable administrator key in the test copy, keeps the actual host key and checks strict
SSH pinning, writable root, systemd PID 1, dpkg, Ethernet and the serial-port mask. Static
addresses in the test copy use a documentation-only network. The original archive is mounted
read-only.

If a Btrfs UUID is configured, the test creates two **regular temporary image files** with
mirrored data and metadata. With a PBS payload, it checks the services, the local API and
the HTTPS landing page. Success ends with `HS210_VM_OK`. This does not test the physical
bootloader, SATA drives, RTC accuracy, SMART health, power recovery, wake from shutdown, or
a PBS backup and restore.

## Boot and runtime

The board initramfs provides the ext4 root, so fstab contains no root entry. The intended
tree is `.qpkg/NASRevival/native` within the first disk's third partition. Use
`net.ifnames=0`. The initramfs must move devtmpfs, proc, sysfs and a fresh 48 MiB tmpfs at
`/run` into the bind-mounted tree before switching to `/sbin/init`. It must release its DHCP
client and SSH listener before handoff.

The archive deliberately omits `/etc/hs210-native-enabled`. The [installation
helper](../install/stage-root) checks the full PBS build, preserves numeric owners and ACLs,
protects the underlying empty mountpoint with mode 000 and the immutable flag, then writes
the marker `hs210-native-v1` last. The helper requires both an overlay and a configured
Btrfs UUID. The standalone build is suitable for the VM test without a datastore. Read the
[main installation guide](../INSTALL.md) before touching disks. Keep the reserved raw boot
regions clear.

SSH starts independently from PBS. The network service chooses the first carrier on eth0 or
eth1. To verify the native SSH endpoint after a deliberate installation, use the matching
host pin.

```sh
./install/check-ssh native "$host" "$HOME/.ssh/id_ed25519" "$private/with-pbs/known_hosts"
```

* `hs210-status` prints systemd, clock, SMART and storage information. The system uses
  systemd-timesyncd, a volatile journal limited to 12 MiB and Debian smartmontools. SMART
  health queries skip disks in standby. No email delivery or scheduled self-tests are
  configured here.
* The serial getty on ttyS1 is masked because the UART belongs to the QNAP PIC. When
  explicitly enabled, `hs210-power` checks the HS-210 device tree, MAC and UART before
  sending the TS-219-family power-recovery command and requesting magic-packet Wake-on-LAN.
  Keep this option unset on unverified hardware. The separate initramfs handles the early
  PIC watchdog.
* The optional Btrfs mount uses relatime, nofail, noexec, nodev and nosuid with a 30-second
  device timeout. It never requests a degraded mount. Both PBS units wait for the mount and
  use a separate 32 MiB tmpfs for locks. If storage is missing, verify both devices and the
  filesystem identity before restarting PBS. Check the actual mount and both RAID1 profiles
  before creating any datastore.
* PBS generates its own authentication material and TLS certificate at first startup. The
  independent SSH login does not configure PBS credentials. The API listens locally on TCP
  82 and the proxy on TCP 8007. Keep the device on a trusted network. No datastore, user
  tokens or schedules are created by this build.

## Combined boot and missing-storage tests

When the build contains a PBS payload and a Btrfs filesystem UUID, run
the two additional tests in [the main build guide](../BUILD.md#4-check-the-combined-handoff-before-installation).

* `./debian/test OUTPUT AUTO_BUILD SLOTS` boots the real autoboot initramfs
  in an ARM926 VM with disposable MBR disks. The test verifies vda3 for
  Debian and vda4 and vdb3 for the mirrored storage.
* `./debian/test OUTPUT --missing-mirror` deliberately withholds the two
  Btrfs members. The guest must reach systemd running state with writable
  SSH. Both PBS units must be skipped without starting their executables.
  The underlying directory must remain empty.

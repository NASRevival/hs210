# Proxmox Backup Server 4.2.15 for the QNAP HS-210

Build a userspace overlay for **native Debian 13 armel** on the Marvell
Feroceon ARMv5TE. The HS-210 lacks hardware floating point. The build uses
`armv5te-unknown-linux-gnueabi`, the GNU soft-float EABI and an emulated
ARM926 for the tests. The PBS fork supplies the optional `CONFIG_ARMEL=1`
profile. The [builder](https://github.com/NASRevival/backup-builder)
supplies the Docker toolchain and web assets.

## Build on an x86-64 Linux workstation

Install Bash, Git, GNU tar, coreutils, grep, sed and Docker with the Linux
engine. Use a user account that can run Docker. Allow several GiB for the
compiler, Debian Rust sources, Docker layers and the Cargo target directory.
The first build needs access to Debian, Proxmox and Rust package servers.
Run these commands from a new parent directory. Use trusted checkouts.

```bash
set -euo pipefail
git clone https://github.com/NASRevival/hs210.git
git clone https://github.com/NASRevival/proxmox-backup.git
git clone https://github.com/NASRevival/backup-builder.git
git -C proxmox-backup checkout --detach "${PBS_REF:-da3a5b29bcc85940a7333ed1b62967661b89c209}"
git -C backup-builder checkout --detach "${BUILDER_REF:-f2d2a1157102dd74df4b54aeafb3574986645579}"
hs210/pbs/build "$PWD/build/pbs"
(cd build/pbs && sha256sum -c hs210-pbs-armel.tar.gz.sha256)
```

Use a new output directory outside `pbs/` for each build. Set `PBS_REF` and `BUILDER_REF`
to reviewed Git revisions before running the commands to pin both checkouts.
The build exports PBS from the checked-out commit and records the source
revisions and the UI archive checksum in `sources.txt`. Run from clean trees
so the recorded revisions describe the build scripts as well. The scripts
operate on local build files and Docker containers. They require no NAS
connection, SSH credentials, mounted system disk or running PBS instance.

### Inputs and offline builds

| Environment variable | Default or required content |
| --- | --- |
| `PBS_SOURCE` | Sibling `proxmox-backup` checkout with `lab/arm-build/armel.patch` and PBS `4.2.15-1` |
| `PBS_BUILDER` | Sibling `backup-builder` checkout with the `armel` Docker stage |
| `PVE_XTERMJS` | Local Git repository containing commit `57c1ad7c6937b7a6e42733c4938330866c36ba5c`. By default the script clones [pve-xtermjs](https://git.proxmox.com/git/pve-xtermjs.git) and exports `.cargo` and `termproxy` at this commit |
| `PBS_WEB_ASSETS` | Trusted uncompressed tar created with `backup-builder/web-assets`. By default the builder extracts static UI files from the Proxmox `4.2.15-1` packages |
| `PBS_IMAGE` | Existing compatible local armel toolchain image. By default the first runner invocation builds `nasrevival-build:armel` |

For an offline rebuild, keep both local checkouts, the xtermjs Git repository,
the asset tar and the complete toolchain image. Run from the same parent
directory after preparing these inputs.

```bash
PVE_XTERMJS="$PWD/pve-xtermjs" \
PBS_WEB_ASSETS="$PWD/build/pbs/web-assets.tar" \
PBS_IMAGE=nasrevival-build:armel \
    hs210/pbs/build "$PWD/build/pbs-offline"
```

The exported termproxy manifest gets a local `[workspace]` section so that
Cargo can build it independently inside the PBS tree. Cargo runs offline.
The tested toolchain uses Rust 1.94.1, the Debian
`portable-atomic` 1.10.0 sources and patches for `proxmox-sys` 1.0.6,
`proxmox-apt-history` 0.1.2 and `proxmox-s3-client` 1.4.3. Package mirrors
change. Retain the matching Docker image and asset tar if a version disappears.
The archive checksum verifies a particular build. Rebuilds can differ.

## Outputs and Debian integration

The output directory contains the configured tree in `src/`, the UI input
in `web-assets.tar`, `sources.txt`, `index-test.log` and the tested
`hs210-pbs-armel.tar.gz` with its `.sha256` file. The archive contains only
files under `usr/`.

- `usr/bin/proxmox-backup-manager` and `usr/bin/termproxy`
- `usr/lib/arm-linux-gnueabi/proxmox-backup/proxmox-backup-api` and `proxmox-backup-proxy`
- `usr/share/javascript/` and `usr/share/pve-xtermjs/` for the web console
- `usr/share/doc/hs210-pbs/` for source provenance, copyright notices and the loader's `runtime-libs` list

For a disposable VM test, pass the archive to the [Debian builder](../debian/)
with `PBS_TARBALL`.
That step supplies the service units, `backup` account, directories and
Debian runtime libraries, including `libsgutils2-1.48`. The PBS build does
not initialize any datastore. Treat the subsequent Debian output as private.

```bash
PBS_TARBALL="$PWD/build/pbs/hs210-pbs-armel.tar.gz" \
    hs210/debian/build "${ADMIN_PUB:?set the path to your public key}" "$PWD/build/private-debian"
hs210/debian/test "$PWD/build/private-debian"
```

For a real installation, follow the [Debian guide](../debian/README.md)
to set `PBS_UUID` and protect the datastore mount.

Keep IPv6 support available for the native proxy's dual-stack socket and
keep TCP 82 local. Enable `CONFIG_KUSER_HELPERS=y` on the ARM kernel with
helper version 5 or newer for shared 64-bit counters. The service runtime
requires a writable tmpfs at `/run/proxmox-backup`. Use the native Linux
6.12 kernel and Debian service definitions supplied by this project.

## Checks and scope

The build checks a fixed index with logical offsets beyond 4 GiB under
QEMU. Packaging checks all four ELF binaries for ARMv5TE and the soft-float
ABI, asks the ARM dynamic loader to resolve their dependencies and tests a
lock-free 64-bit counter across the 32-bit boundary with two threads.

A separate disposable container with networking disabled unpacks the archive.
It starts the API as root and the proxy as `backup`, requests the API on
loopback, checks the HTTPS page title, compares the downloaded JavaScript
with the packaged file and runs the manager's help command. Certificate
verification is skipped only for this isolated container's temporary
self-signed certificate. The container has no host port mappings. Warnings
about syslog or `ip link` can appear in the minimal build environment.

To repeat just packaging and the smoke test after a failure, keep the
complete build directory and run `hs210/pbs/package "$PWD/build/pbs"` with
the same `PBS_IMAGE`. It refuses to overwrite an existing final archive.

These checks cover userspace startup and the UI. Before relying on the
system, verify the mounted data volume, create a disposable datastore and
perform a real backup, verification and restore on the intended hardware.
This overlay covers the two server daemons, manager and terminal proxy.
Additional upstream components, Debian package upgrades and a restore
workflow require separate testing.

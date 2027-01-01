FROM debian:trixie-slim AS tools
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ca-certificates debootstrap debian-archive-keyring e2fsprogs cpio gzip tar \
    dropbear-bin openssh-client qemu-system-arm python3 && rm -rf /var/lib/apt/lists/*

FROM tools AS compiler
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    linux-source-6.12 gcc-arm-linux-gnueabihf build-essential bc bison flex libelf-dev libssl-dev kmod xz-utils
COPY vm-kernel /tmp/vm-kernel
RUN bash /tmp/vm-kernel

FROM tools AS builder
COPY --from=compiler /vm /vm

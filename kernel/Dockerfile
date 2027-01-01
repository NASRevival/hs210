FROM debian:trixie-slim
# Keep armel programs in a staging tree, never run package maintainer scripts.
RUN dpkg --add-architecture armel && apt-get update && \
    apt-get install -y --no-install-recommends bc bison build-essential ca-certificates \
      cpio device-tree-compiler dropbear-bin e2fsprogs flex gcc-arm-linux-gnueabihf \
      libelf-dev libssl-dev linux-source-6.12 openssh-client python3 qemu-system-arm \
      qemu-user u-boot-tools xz-utils && \
    mkdir -p /opt/linux /armel/tree && \
    tar -xf /usr/src/linux-source-6.12.tar.xz --strip-components=1 -C /opt/linux && \
    cd /armel && apt-get download busybox-static:armel dropbear-bin:armel libc6:armel \
      libcrypt1:armel libtomcrypt1:armel libtommath1:armel zlib1g:armel libgcc-s1:armel \
      mdadm:armel kexec-tools:armel strace:armel util-linux:armel libblkid1:armel \
      libcap2:armel libgmp10:armel libmount1:armel libpcre2-8-0:armel libselinux1:armel \
      libsmartcols1:armel libtinfo6:armel libudev1:armel && \
    for p in *.deb; do dpkg-deb -x "$p" tree || exit 1; done && \
    sha256sum *.deb > SHA256SUMS && rm -f *.deb && rm -rf /var/lib/apt/lists/*
WORKDIR /board
# OpenSSH looks up the numeric caller, even for its offline fingerprint checks.
ARG BUILD_UID=1000
RUN if ! getent passwd "$BUILD_UID" >/dev/null; then useradd -M -u "$BUILD_UID" builder; fi

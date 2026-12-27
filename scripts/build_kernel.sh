#!/usr/bin/env bash
# Build mainline Linux 7.3.10 for Cudy WR300 v1 (MT7628A) with our patches/config.
#
# Usage:
#   scripts/build_kernel.sh /path/to/linux-7.3.10
#
# Requirements: clang/lld 21.x, make, binutils, mkimage (u-boot-tools).
# Output:
#   ./out/kernel_wr300_final.uImage

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
KSRC="${1:-${KSRC:-}}"
if [ -z "$KSRC" ] || [ ! -d "$KSRC" ]; then
    echo "Usage: $0 /path/to/linux-7.3.10" >&2
    exit 1
fi

cd "$KSRC"

# 1. Device tree + Kconfig/Makefile hook, tx-ring fix, AMNEZIAWG_DEPS option.
for p in "$REPO_DIR"/kernel/patches/*.patch; do
    echo "==> applying $(basename "$p")"
    patch -p1 --forward < "$p" || {
        # Allow re-running on a tree where patches are already applied.
        patch -p1 --reverse --dry-run < "$p" >/dev/null 2>&1 || exit 1
    }
done

# 2. Verified kernel config (includes built-in DTB, DSA, nftables, AWG deps,
#    squashfs-xz, jffs2, overlayfs, gpio-keys-polled, LEDs, usb? no).
cp "$REPO_DIR/kernel/wr300.config" .config

# 3. Build.
command -v clang >/dev/null
make ARCH=mips LLVM=1 olddefconfig
make ARCH=mips LLVM=1 -j"$(nproc)"

# 4. Wrap gzip-compressed kernel as legacy MIPS uImage.
mkdir -p "$REPO_DIR/out"
mkimage -A mips -O linux -T kernel -C gzip \
    -a 0x80000000 -e 0x80000000 \
    -n "WR300 mainline 7.3.10 OpenWrt" \
    -d arch/mips/boot/compressed/vmlinux.bin.z \
    "$REPO_DIR/out/kernel_wr300_final.uImage"

ls -l "$REPO_DIR/out/kernel_wr300_final.uImage"

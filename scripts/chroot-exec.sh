#!/usr/bin/env bash
set -euo pipefail

if [ $# -eq 0 ]; then
  echo "Использование: $0 <команда для выполнения в chroot distro.img>" >&2
  exit 1
fi

IMG="${KENSAN_IMG:-distro.img}"
MNT="/mnt/kensan"
HOST_NOTMPFS="${KENSAN_HOST_NOTMPFS:-/var/tmp/kensan-notmpfs}"
HOST_DISTFILES="${KENSAN_HOST_DISTFILES:-/var/cache/distfiles}"
HOST_GENTOO_REPO="${KENSAN_HOST_GENTOO_REPO:-/var/db/repos/gentoo}"

LOOP=""
cleanup() {
  sudo umount -R "$MNT" 2>/dev/null || true
  [ -n "$LOOP" ] && sudo losetup -d "$LOOP" 2>/dev/null || true
}
trap cleanup EXIT

LOOP=$(sudo losetup -Pf --show "$IMG")
sudo mkdir -p "$MNT"
sudo mount "${LOOP}p2" "$MNT"
sudo mkdir -p "$MNT/boot"
sudo mount "${LOOP}p1" "$MNT/boot"

# Ensure host-side heavy build scratch and distfiles directories exist
PORTAGE_UID=$(sudo chroot "$MNT" id -u portage)
PORTAGE_GID=$(sudo chroot "$MNT" id -g portage)
sudo mkdir -p "$HOST_NOTMPFS" "$HOST_DISTFILES"
sudo chown "${PORTAGE_UID}:${PORTAGE_GID}" "$HOST_NOTMPFS"
sudo chmod 0775 "$HOST_NOTMPFS"

sudo mkdir -p "$MNT/var/tmp/notmpfs" "$MNT/var/cache/distfiles" "$MNT/var/db/repos/gentoo"
sudo mount --bind "$HOST_NOTMPFS" "$MNT/var/tmp/notmpfs"
sudo mount --bind "$HOST_DISTFILES" "$MNT/var/cache/distfiles"

if [ "${KENSAN_NO_BIND_GENTOO:-0}" != "1" ] && [ -d "$HOST_GENTOO_REPO" ]; then
  sudo mount --bind "$HOST_GENTOO_REPO" "$MNT/var/db/repos/gentoo"
  sudo mount -o remount,bind,ro "$MNT/var/db/repos/gentoo"
fi

sudo cp --dereference /etc/resolv.conf "$MNT/etc/resolv.conf"

sudo mount -t proc proc "$MNT/proc"
sudo mount --rbind /sys "$MNT/sys"
sudo mount --make-rslave "$MNT/sys"
sudo mount --rbind /dev "$MNT/dev"
sudo mount --make-rslave "$MNT/dev"
sudo mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs "$MNT/run"

sudo chroot "$MNT" /usr/bin/env -i HOME=/root TERM="${TERM:-xterm}" PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8 /bin/bash -lc "$*"

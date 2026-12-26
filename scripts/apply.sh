#!/usr/bin/env bash
set -euo pipefail

IMG="distro.img"
MNT="/mnt/kensan"
LOOP=$(sudo losetup -Pf --show "$IMG")

cleanup() {
  sudo umount -R "$MNT" 2>/dev/null || true
  sudo losetup -d "$LOOP" 2>/dev/null || true
}
trap cleanup EXIT

sudo mkdir -p "$MNT"
sudo mount "${LOOP}p2" "$MNT"

sudo rsync -a --chown=0:0 rootfs/ "$MNT/"
sudo mkdir -p "$MNT/var/db/repos/kensan"
sudo rsync -a --delete --chown=0:0 overlay/ "$MNT/var/db/repos/kensan/"
sudo ln -snf ../../var/db/repos/kensan/profiles/binsui/0.0.1 "$MNT/etc/portage/make.profile"

echo "Правки из rootfs/ и overlay/ применены в $IMG."

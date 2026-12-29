#!/usr/bin/env bash
set -euo pipefail

IMG="distro.img"
MNT="/mnt/kensan"
LOOP=""
cleanup() {
  sudo umount -R "$MNT" 2>/dev/null || true
  [ -n "$LOOP" ] && sudo losetup -d "$LOOP" 2>/dev/null || true
}
trap cleanup EXIT

LOOP=$(sudo losetup -Pf --show "$IMG")
sudo mkdir -p "$MNT"
sudo mount "${LOOP}p2" "$MNT"

sudo rsync -a --chown=0:0 rootfs/ "$MNT/"
sudo chmod 700 "$MNT/root" "$MNT/etc/ssh/sshd_config.d"
sudo chmod 600 "$MNT/etc/ssh/sshd_config.d/90-kensan.conf"
sudo mkdir -p "$MNT/var/db/repos/kensan"
sudo rsync -a --delete --chown=0:0 overlay/ "$MNT/var/db/repos/kensan/"
sudo ln -snf ../../var/db/repos/kensan/profiles/binsui/0.0.2 "$MNT/etc/portage/make.profile"
sudo chroot "$MNT" env-update

echo "Правки из rootfs/ и overlay/ применены в $IMG."

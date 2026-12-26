#!/usr/bin/env bash
set -euo pipefail

IMG="distro.img"
MNT="/mnt/kensan"
STAGE3=$(ls stage3-amd64-openrc-*.tar.xz 2>/dev/null | head -n1)
[ -n "$STAGE3" ] || { echo "stage3-*.tar.xz не найден"; exit 1; }

LOOP=""
cleanup() {
  sudo umount -R "$MNT" 2>/dev/null || true
  [ -n "$LOOP" ] && sudo losetup -d "$LOOP" 2>/dev/null || true
}
trap cleanup EXIT

rm -f "$IMG"
truncate -s 20G "$IMG"
LOOP=$(sudo losetup -Pf --show "$IMG")

sudo sfdisk "$LOOP" <<PART
label: gpt
size=512M, type=U
type=L
PART
sudo partx -u "$LOOP"

sudo mkfs.vfat -F32 "${LOOP}p1"
sudo mkfs.ext4 -F "${LOOP}p2"

sudo mkdir -p "$MNT"
sudo mount "${LOOP}p2" "$MNT"
sudo mkdir -p "$MNT/boot"
sudo mount "${LOOP}p1" "$MNT/boot"

sudo tar xpf "$STAGE3" --xattrs-include='*.*' --numeric-owner -C "$MNT"
echo "root:kensan" | sudo chroot "$MNT" chpasswd

UUID_ESP=$(sudo blkid -s UUID -o value "${LOOP}p1")
UUID_ROOT=$(sudo blkid -s UUID -o value "${LOOP}p2")
sudo tee "$MNT/etc/fstab" >/dev/null <<FSTAB
UUID=$UUID_ROOT  /      ext4  defaults,noatime  0 1
UUID=$UUID_ESP   /boot  vfat  defaults,noatime  0 2
FSTAB

cleanup
trap - EXIT

cp --sparse=always "$IMG" distro-clean.img
echo "Готово: $IMG и эталон distro-clean.img созданы."

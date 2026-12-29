#!/usr/bin/env bash
set -euo pipefail

IMG="distro.img"
IMG_SIZE="${KENSAN_IMG_SIZE:-40G}"
MNT="/mnt/kensan"
STAGE3=$(ls stage3-amd64-openrc-*.tar.xz 2>/dev/null | head -n1)
[ -n "$STAGE3" ] || { echo "stage3-*.tar.xz не найден"; exit 1; }

LOOP=""
cleanup() {
  sudo umount -R "$MNT" 2>/dev/null || true
  [ -n "$LOOP" ] && sudo losetup -d "$LOOP" 2>/dev/null || true
}
trap cleanup EXIT

rm -f "$IMG" ovmf_vars.fd
truncate -s "$IMG_SIZE" "$IMG"
LOOP=$(sudo losetup -Pf --show "$IMG")

sudo sfdisk "$LOOP" <<PART
label: gpt
size=1G, type=U, name="EFI"
type=L, name="kensan-root"
PART
sudo partx -u "$LOOP"

sudo mkfs.vfat -F32 -n KENSAN_EFI "${LOOP}p1"
sudo mkfs.ext4 -F -L kensan-root "${LOOP}p2"

sudo mkdir -p "$MNT"
sudo mount "${LOOP}p2" "$MNT"
sudo mkdir -p "$MNT/boot"
sudo mount "${LOOP}p1" "$MNT/boot"

sudo tar xpf "$STAGE3" --xattrs-include='*.*' --numeric-owner -C "$MNT"
echo "root:kensan" | sudo chroot "$MNT" chpasswd

# Enforce strict source-only builds (remove default stage3 binary host config)
sudo rm -f "$MNT/etc/portage/binrepos.conf/gentoo.conf"

# Create disk-backed build directory for heavy packages (qtwebengine, libreoffice, llvm)
sudo chroot "$MNT" /bin/bash -c 'mkdir -p /var/tmp/notmpfs && chown portage:portage /var/tmp/notmpfs && chmod 0775 /var/tmp/notmpfs'

UUID_ESP=$(sudo blkid -s UUID -o value "${LOOP}p1")
UUID_ROOT=$(sudo blkid -s UUID -o value "${LOOP}p2")
sudo tee "$MNT/etc/fstab" >/dev/null <<FSTAB
UUID=$UUID_ROOT  /      ext4  defaults,noatime             0 1
UUID=$UUID_ESP   /boot  vfat  defaults,noatime,umask=0077  0 2
FSTAB

sudo mkdir -p "$MNT/etc/kernel"
sudo tee "$MNT/etc/kernel/cmdline" >/dev/null <<CMDLINE
root=UUID=$UUID_ROOT rw quiet splash loglevel=3 rd.udev.log_level=3 vt.global_cursor_default=0
CMDLINE

cleanup
trap - EXIT

cp --sparse=always "$IMG" distro-clean.img
echo "Готово: sparse-образ $IMG ($IMG_SIZE) и эталон distro-clean.img созданы."

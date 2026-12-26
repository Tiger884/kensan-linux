#!/usr/bin/env bash
set -euo pipefail

KERNEL="/boot/vmlinuz-6.18.67-gentoo-LtLatigo-xe"
IMG="distro.img"

qemu-system-x86_64 \
  -enable-kvm \
  -cpu host \
  -smp 4 \
  -m 4G \
  -kernel "$KERNEL" \
  -append "root=/dev/nvme0n1p2 rw console=ttyS0 console=tty0" \
  -drive file="$IMG",format=raw,if=none,id=nvm \
  -device nvme,serial=kensan,drive=nvm \
  -vga std \
  -display gtk \
  -serial stdio \
  -net nic,model=e1000 -net user \
  -snapshot \
  "$@"

#!/usr/bin/env bash
set -euo pipefail

REGEN_INITRAMFS=0
for arg in "$@"; do
  case "$arg" in
    --regen-initramfs) REGEN_INITRAMFS=1 ;;
    *) echo "Неизвестный аргумент: $arg (поддерживается: --regen-initramfs)" >&2; exit 1 ;;
  esac
done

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
sudo mkdir -p "$MNT/boot"
sudo mount "${LOOP}p1" "$MNT/boot"

# Ensure legacy file /etc/portage/package.env does not block directory sync
if [ -f "$MNT/etc/portage/package.env" ] && [ ! -d "$MNT/etc/portage/package.env" ]; then
  sudo rm -f "$MNT/etc/portage/package.env"
fi
sudo rm -f "$MNT/etc/portage/binrepos.conf/gentoo.conf"

sudo rsync -a --chown=0:0 rootfs/ "$MNT/"
sudo chmod 700 "$MNT/root" "$MNT/etc/ssh/sshd_config.d"
sudo chmod 600 "$MNT/etc/ssh/sshd_config.d/90-kensan.conf"

UUID_ROOT=$(sudo blkid -s UUID -o value "${LOOP}p2")
sudo mkdir -p "$MNT/etc/kernel"
sudo tee "$MNT/etc/kernel/cmdline" >/dev/null <<CMDLINE
root=UUID=$UUID_ROOT rw quiet splash loglevel=3 rd.udev.log_level=3 vt.global_cursor_default=0
CMDLINE

sudo mkdir -p "$MNT/var/db/repos/kensan"
sudo rsync -a --delete --chown=0:0 overlay/ "$MNT/var/db/repos/kensan/"

if [ -d "overlay/profiles/binsui/0.0.3" ]; then
  sudo ln -snf ../../var/db/repos/kensan/profiles/binsui/0.0.3 "$MNT/etc/portage/make.profile"
else
  sudo ln -snf ../../var/db/repos/kensan/profiles/binsui/0.0.2 "$MNT/etc/portage/make.profile"
fi

# Mount isolated pseudo-filesystems for safe chroot configuration
sudo mount -t proc proc "$MNT/proc"
sudo mount --rbind /sys "$MNT/sys"
sudo mount --make-rslave "$MNT/sys"
sudo mount --rbind /dev "$MNT/dev"
sudo mount --make-rslave "$MNT/dev"
sudo mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs "$MNT/run"

sudo chroot "$MNT" /usr/bin/env -i HOME=/root TERM="${TERM:-xterm}" PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8 /bin/bash -eu -c '
  mkdir -p /var/tmp/notmpfs
  chown portage:portage /var/tmp/notmpfs
  chmod 0775 /var/tmp/notmpfs

  if [ -x /usr/sbin/locale-gen ]; then
    if ! locale -a 2>/dev/null | grep -qi "^ru_RU\.utf8$"; then
      locale-gen
    fi
  fi

  env-update

  # System OpenRC runlevel hygiene
  if [ -x /etc/init.d/elogind ]; then
    rc-update add elogind boot >/dev/null 2>&1 || true
  fi
  for svc in dbus NetworkManager bluetooth cupsd avahi-daemon kensan-plymouth-quit display-manager; do
    if [ -x "/etc/init.d/${svc}" ]; then
      rc-update add "${svc}" default >/dev/null 2>&1 || true
    fi
  done

  # Purge conflicting / legacy network & display daemons
  for bad in dhcpcd xdm acpid consolekit; do
    rc-update del "${bad}" boot default >/dev/null 2>&1 || true
  done
  for netlink in /etc/runlevels/boot/net.* /etc/runlevels/default/net.*; do
    [ -L "${netlink}" ] || continue
    base=$(basename "${netlink}")
    if [ "${base}" != "net.lo" ]; then
      rc-update del "${base}" boot default >/dev/null 2>&1 || true
    fi
  done

  # Create or refresh desktop user "kensan" with available desktop groups
  if ! id -u kensan >/dev/null 2>&1; then
    useradd -m -s /bin/bash kensan
    echo "kensan:kensan" | chpasswd
  fi

  avail_groups=""
  for grp in wheel video render audio pipewire input plugdev usb lp lpadmin; do
    if getent group "${grp}" >/dev/null 2>&1; then
      avail_groups="${avail_groups:+${avail_groups},}${grp}"
    fi
  done
  if [ -n "${avail_groups}" ]; then
    usermod -G "${avail_groups}" kensan
  fi

  # Enable deterministic OpenRC user services for desktop user "kensan"
  u_home=$(getent passwd kensan | cut -d: -f6)
  if [ -n "${u_home}" ] && [ -d "${u_home}" ]; then
    install -d -m 0755 -o kensan -g kensan \
      "${u_home}/.config" \
      "${u_home}/.config/rc" \
      "${u_home}/.config/rc/runlevels" \
      "${u_home}/.config/rc/runlevels/default"
    tmp_rt="/run/kensan-rc-init"
    install -d -m 0700 -o kensan -g kensan "${tmp_rt}"
    for usvc in dbus pipewire pipewire-pulse wireplumber; do
      if [ -x "/etc/user/init.d/${usvc}" ]; then
        su -s /bin/sh kensan -c "HOME=\"${u_home}\" XDG_RUNTIME_DIR=\"${tmp_rt}\" rc-update --user add ${usvc} default" >/dev/null 2>&1 || true
      fi
    done
    rm -rf "${tmp_rt}"
  fi

  # Maintain systemd-boot EFI binary on /boot ESP when systemd-utils[boot] is present
  if [ -x /usr/bin/bootctl ] && [ -f /usr/lib/systemd/boot/efi/systemd-bootx64.efi ]; then
    if [ ! -f /boot/EFI/BOOT/BOOTX64.EFI ]; then
      bootctl --esp-path=/boot --no-variables install >/dev/null 2>&1 || true
    else
      bootctl --esp-path=/boot --no-variables update >/dev/null 2>&1 || true
    fi
    mkdir -p /boot/loader
    cat > /boot/loader/loader.conf <<LOADER
timeout 0
console-mode keep
editor no
LOADER
  fi
'

if [ "$REGEN_INITRAMFS" -eq 1 ]; then
  sudo chroot "$MNT" /usr/bin/env -i HOME=/root TERM="${TERM:-xterm}" PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8 /bin/bash -eu -c '
    if qlist -I sys-kernel/gentoo-kernel-bin >/dev/null 2>&1; then
      emerge --config sys-kernel/gentoo-kernel-bin
    elif command -v dracut >/dev/null 2>&1; then
      dracut --regenerate-all --force
    fi
  '
fi

echo "Правки из rootfs/ и overlay/ успешно применены в $IMG."

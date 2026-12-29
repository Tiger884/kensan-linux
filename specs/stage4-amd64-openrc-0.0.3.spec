# Kensan Linux 0.0.3 (binsui) reference catalyst stage4 specification (Desktop Edition, OpenRC, amd64)
# Build Host usage (dev-util/catalyst >= 4.2.0, foundation for hizukuri in v0.0.4+):
#   catalyst -f specs/stage4-amd64-openrc-0.0.3.spec

subarch: amd64
version_stamp: openrc-0.0.3
target: stage4
rel_type: kensan-binsui
profile: kensan:binsui/0.0.3
snapshot_treeish: @REPO_SNAPSHOT@
source_subpath: kensan-binsui/stage3-amd64-openrc-latest
compression_mode: pixz
portage_confdir: /var/db/repos/kensan/rootfs/etc/portage
repos: /var/db/repos/kensan

# Portable baseline flags; host-specific tuning runs post-install via `uchigumo flags --apply`
cflags: -O2 -pipe
cxxflags: -O2 -pipe

stage4/use:
	-systemd
	-branding
	elogind
	wayland
	pipewire
	pulseaudio
	qt6
	kde

stage4/packages:
	app-kensan/kensan-meta
	sys-kernel/gentoo-kernel-bin
	sys-kernel/linux-firmware
	sys-kernel/dracut
	sys-kernel/installkernel

stage4/rcadd:
	elogind|boot
	dbus|default
	NetworkManager|default
	bluetooth|default
	cupsd|default
	avahi-daemon|default
	kensan-plymouth-quit|default
	display-manager|default

stage4/rcdel:
	dhcpcd|default

stage4/hostname: kensan

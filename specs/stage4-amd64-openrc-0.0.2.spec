# Kensan Linux 0.0.2 (binsui) reference catalyst stage4 specification (OpenRC, portable amd64)
# Build Host usage (dev-util/catalyst >= 4.2.0): catalyst -f specs/stage4-amd64-openrc-0.0.2.spec

subarch: amd64
version_stamp: kensan-binsui-0.0.2
target: stage4
rel_type: default
profile: kensan:binsui/0.0.2
snapshot_treeish: stable
source_subpath: default/stage3-amd64-openrc-latest
portage_confdir: /etc/catalyst/portage/kensan
repos: /var/db/repos/kensan

# Portable baseline flags; host-specific tuning runs post-install via `uchigumo flags --apply`
cflags: -O2 -pipe
cxxflags: -O2 -pipe

stage4/use:
	-systemd
	-branding

stage4/packages:
	app-kensan/kensan-meta
	sys-kernel/gentoo-kernel-bin
	sys-kernel/linux-firmware
	net-misc/dhcpcd

stage4/rcadd:
	sshd|default
	dhcpcd|default
	cronie|default

stage4/hostname: kensan

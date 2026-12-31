# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit optfeature python-single-r1

DESCRIPTION="Atomic Zero-Brick kernel, initramfs/UKI, and bootloader manager for Kensan Linux"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"
IUSE="+openrc +polkit"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

RDEPEND="
	${PYTHON_DEPS}
	>=app-kensan/kensan-lib-${PV}[${PYTHON_SINGLE_USEDEP}]
	>=app-admin/eclean-kernel-2.99.10[zstd]
	>=sys-kernel/installkernel-68
	app-eselect/eselect-kernel
	sys-apps/kmod
	sys-apps/portage
	sys-devel/binutils
	polkit? ( sys-auth/polkit )
"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_domodule "${FILESDIR}/tansetsu_lib"
	python_doscript "${FILESDIR}/tansetsu"

	keepdir /var/lib/tansetsu

	# Direct non-symlink helper for Polkit (avoids Gentoo bug #961117 pkexec + python-exec2)
	if use polkit; then
		exeinto /usr/libexec/kensan
		newexe "${FILESDIR}/tansetsu-helper.py" tansetsu-helper
		sed -i "1s|^#!.*|#!/usr/bin/${EPYTHON}|" "${ED}/usr/libexec/kensan/tansetsu-helper" || die

		insinto /usr/share/polkit-1/actions
		doins "${FILESDIR}/org.kensanlinux.tansetsu.policy"
	fi

	if use openrc; then
		newinitd "${FILESDIR}/tansetsu-mark-booted.initd" tansetsu-mark-booted
	fi
}

pkg_postinst() {
	optfeature "initramfs and UKI generation" sys-kernel/dracut
	optfeature "GRUB2 bootloader integration" sys-boot/grub
	optfeature "systemd-boot and UKI stub on OpenRC" "sys-apps/systemd-utils[boot,kernel-install]"
	optfeature "UEFI NVRAM diagnostics (EFISTUB)" sys-boot/efibootmgr
	optfeature "graphical boot splash on OpenRC" "sys-boot/plymouth" "sys-boot/plymouth-openrc-plugin"
}

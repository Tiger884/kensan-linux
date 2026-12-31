# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit udev

DESCRIPTION="Hierarchical device-family and SKU/model kernel config fragments and udev rules for Kensan Linux"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

IUSE="
	kensan_device_family_surface
	kensan_device_model_surface-laptop-studio-1964
"

REQUIRED_USE="
	kensan_device_model_surface-laptop-studio-1964? ( kensan_device_family_surface )
"

src_install() {
	if use kensan_device_family_surface; then
		insinto /etc/kernel/config.d
		doins "${FILESDIR}/40-surface-base.config"
		udev_dorules "${FILESDIR}/90-kensan-surface-backlight.rules"
	fi

	if use kensan_device_model_surface-laptop-studio-1964; then
		insinto /etc/kernel/config.d
		doins "${FILESDIR}/50-surface-laptop-studio-1964.config"
		udev_dorules "${FILESDIR}/91-kensan-surface-laptop-studio-1964-kbd.rules"
	fi
}

pkg_postinst() {
	udev_reload

	if use kensan_device_family_surface; then
		elog "Installed Surface family kernel config fragment: /etc/kernel/config.d/40-surface-base.config"
	fi
	if use kensan_device_model_surface-laptop-studio-1964; then
		elog "Installed Surface Laptop Studio (SKU 1964) kernel config fragment: /etc/kernel/config.d/50-surface-laptop-studio-1964.config"
		elog "Kernel updates via 'tansetsu update' or sys-kernel/gentoo-kernel will merge these fragments automatically."
	fi
}

pkg_postrm() {
	udev_reload
}

# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit udev

DESCRIPTION="Hierarchical 3-level (family -> series -> SKU) kernel config fragments, udev rules, and input capabilities for Kensan Linux"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

IUSE="
	kensan_device_family_surface
	kensan_device_series_surface-laptop-studio
	kensan_device_model_surface-laptop-studio-1964
"

REQUIRED_USE="
	kensan_device_series_surface-laptop-studio? ( kensan_device_family_surface )
	kensan_device_model_surface-laptop-studio-1964? ( kensan_device_series_surface-laptop-studio )
"

src_install() {
	# Declarative hardware shortcuts capabilities and inactive hwdb template (0 side effects)
	insinto /usr/share/kensan/hardware/surface/surface-laptop-studio/surface-laptop-studio-1964
	doins "${FILESDIR}/surface/surface-laptop-studio/surface-laptop-studio-1964/shortcuts-capabilities.json"
	doins "${FILESDIR}/surface/surface-laptop-studio/surface-laptop-studio-1964/90-kensan-surface-laptop-studio.hwdb.example"

	if use kensan_device_family_surface; then
		insinto /etc/kernel/config.d
		doins "${FILESDIR}/40-surface-base.config"
		udev_dorules "${FILESDIR}/90-kensan-surface-backlight.rules"
	fi

	if use kensan_device_series_surface-laptop-studio; then
		insinto /etc/kernel/config.d
		doins "${FILESDIR}/45-surface-laptop-studio.config"
		udev_dorules "${FILESDIR}/91-kensan-surface-laptop-studio-1964-kbd.rules"
	fi

	if use kensan_device_model_surface-laptop-studio-1964; then
		insinto /etc/kernel/config.d
		doins "${FILESDIR}/50-surface-laptop-studio-1964.config"
	fi
}

pkg_postinst() {
	udev_reload

	if use kensan_device_family_surface; then
		elog "Layer 1 (family) : /etc/kernel/config.d/40-surface-base.config"
	fi
	if use kensan_device_series_surface-laptop-studio; then
		elog "Layer 2 (series) : /etc/kernel/config.d/45-surface-laptop-studio.config"
	fi
	if use kensan_device_model_surface-laptop-studio-1964; then
		elog "Layer 3 (model)  : /etc/kernel/config.d/50-surface-laptop-studio-1964.config"
		elog "Shortcuts caps   : /usr/share/kensan/hardware/surface/surface-laptop-studio/surface-laptop-studio-1964/shortcuts-capabilities.json"
	fi
}

pkg_postrm() {
	udev_reload
}

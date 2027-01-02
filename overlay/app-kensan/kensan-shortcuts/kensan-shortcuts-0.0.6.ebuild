# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit python-single-r1

DESCRIPTION="Declarative KDE Plasma 6 Wayland global shortcuts manager and presets for Kensan Linux"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
SRC_URI=""

LICENSE="GPL-2+"
SLOT="0"
KEYWORDS="amd64"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

# dev-libs/glib:2 provides gdbus for org.kde.KGlobalAccel session D-Bus calls
# kde-frameworks/kservice:6 provides kbuildsycoca6 for .desktop cache refresh
RDEPEND="
	${PYTHON_DEPS}
	app-kensan/kensan-lib[${PYTHON_SINGLE_USEDEP}]
	dev-libs/glib:2
	kde-frameworks/kconfig:6
	kde-frameworks/kservice:6
	kde-plasma/kglobalacceld:6
"
BDEPEND="${PYTHON_DEPS}"

S="${WORKDIR}"

src_install() {
	python_domodule "${FILESDIR}"/kensan_shortcuts
	python_doscript "${FILESDIR}"/kensan-shortcuts

	# Declarative TOML presets
	insinto /usr/share/kensan/shortcuts/presets
	doins "${FILESDIR}"/presets/default.toml
	doins "${FILESDIR}"/presets/vim-tiling.toml
	doins "${FILESDIR}"/presets/minimal.toml

	# XDG_DATA_DIRS cascade overrides for app launcher defaults (0 Portage collisions;
	# google-chrome.desktop is installed by app-kensan/kensan-chrome-branding)
	insinto /usr/share/kensan-defaults/share/kglobalaccel
	doins "${FILESDIR}"/kglobalaccel/org.kde.konsole.desktop
	doins "${FILESDIR}"/kglobalaccel/org.kde.kate.desktop
	doins "${FILESDIR}"/kglobalaccel/org.kde.kcalc.desktop

	# KF6 kconf_update one-shot additive migration (Version=6)
	insinto /usr/share/kconf_update
	doins "${FILESDIR}"/kconf_update/kensan-shortcuts.upd
	exeinto /usr/share/kconf_update
	doexe "${FILESDIR}"/kconf_update/kensan-shortcuts-migrate.py
}

pkg_postinst() {
	elog "Kensan Linux 0.0.6 shortcuts subsystem installed (Meta+B -> Kensan Browser / Google Chrome)."
	elog "Existing users can preview changes safely before applying:"
	elog "  kensan-shortcuts status"
	elog "  kensan-shortcuts apply --preset default --pretend"
	elog "To roll back at any time:"
	elog "  kensan-shortcuts rollback --latest"
}

# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Qt6 QML SDDM Wayland/KWin login theme (Ossa Nigra) and drop-in configuration for Kensan Linux 0.0.7"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

RDEPEND="
	>=app-kensan/kensan-artwork-0.0.7
	gui-apps/sddm[elogind,-systemd]
	>=gui-apps/sddm-gentoo-config-0-r2[kwin,-systemd]
"

src_install() {
	insinto /usr/share/sddm/themes/kensan
	doins "${FILESDIR}/metadata.desktop"
	doins "${FILESDIR}/theme.conf"
	doins "${FILESDIR}/Main.qml"

	insinto /etc/sddm.conf.d
	doins "${FILESDIR}/50-kensan.conf"
}

# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="KDE Plasma 6 Look-and-Feel global theme, KensanDark colors, and Konsole profile"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

RDEPEND="
	~app-kensan/kensan-artwork-${PV}
	kde-plasma/breeze:6
	kde-plasma/plasma-workspace:6
"

src_install() {
	local lnf="/usr/share/plasma/look-and-feel/org.kensanlinux.binsui.desktop"

	insinto "${lnf}"
	doins "${FILESDIR}/metadata.json"

	insinto "${lnf}/contents"
	doins "${FILESDIR}/defaults"

	insinto "${lnf}/contents/splash"
	doins "${FILESDIR}/Splash.qml"

	insinto "${lnf}/contents/layouts"
	doins "${FILESDIR}/org.kde.plasma.desktop-layout.js"

	insinto /usr/share/color-schemes
	doins "${FILESDIR}/KensanDark.colors"

	insinto /usr/share/konsole
	doins "${FILESDIR}/Kensan.colorscheme"
	doins "${FILESDIR}/Kensan.profile"
}

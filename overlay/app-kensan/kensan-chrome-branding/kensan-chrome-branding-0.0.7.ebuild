# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit xdg

DESCRIPTION="Kensan Linux 0.0.7 Wayland/Qt6 branding, Ossa startpage, and managed policies for Google Chrome"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
SRC_URI=""
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

RDEPEND="
	>=app-kensan/kensan-artwork-0.0.7
	www-client/google-chrome[qt6]
"

src_install() {
	insinto /etc/opt/chrome/policies/managed
	doins "${FILESDIR}/kensan-browser.json"

	insinto /usr/share/kensan/chrome/startpage
	newins "${FILESDIR}/index-0.0.7.html" index.html

	insinto /usr/share/kensan-defaults/share/applications
	doins "${FILESDIR}/google-chrome.desktop"

	insinto /usr/share/kensan-defaults/share/kglobalaccel
	doins "${FILESDIR}/google-chrome.desktop"
}

pkg_postinst() {
	xdg_pkg_postinst
	elog "Kensan Browser 0.0.7 (Ossa Alba / Ossa Nigra) branding installed."
	elog "Managed policy: /etc/opt/chrome/policies/managed/kensan-browser.json"
	elog "Tip: In Chrome Settings -> Appearance -> Theme, select 'Use Qt' to follow 'kensan theme ossa-alba|ossa-nigra'."
}

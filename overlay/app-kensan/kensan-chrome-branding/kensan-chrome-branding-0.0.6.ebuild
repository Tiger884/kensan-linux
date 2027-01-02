# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit xdg

DESCRIPTION="Kensan Linux Wayland/Qt6 branding, icon, startpage, and managed policies for Google Chrome"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
SRC_URI=""
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

RDEPEND="
	>=app-kensan/kensan-artwork-0.0.6
	www-client/google-chrome[qt6]
"

src_install() {
	# System-wide managed Chrome policies (startpage, bookmarks, zero promotional bloat)
	insinto /etc/opt/chrome/policies/managed
	doins "${FILESDIR}/kensan-browser.json"

	# Dual-theme (Ivory Bone & Amber / Charred Bone & Petroleum) adaptive startpage
	insinto /usr/share/kensan/chrome/startpage
	doins "${FILESDIR}/index.html"

	# XDG_DATA_DIRS cascade overrides (0 Portage collisions with www-client/google-chrome)
	insinto /usr/share/kensan-defaults/share/applications
	doins "${FILESDIR}/google-chrome.desktop"

	insinto /usr/share/kensan-defaults/share/kglobalaccel
	doins "${FILESDIR}/google-chrome.desktop"
}

pkg_postinst() {
	xdg_pkg_postinst
	elog "Kensan Browser (Google Chrome Qt6/Wayland) branding installed."
	elog "Managed policy: /etc/opt/chrome/policies/managed/kensan-browser.json"
	elog "Tip: In Chrome Settings -> Appearance -> Theme, select 'Use Qt' to follow 'kensan theme ivory|charred'."
}

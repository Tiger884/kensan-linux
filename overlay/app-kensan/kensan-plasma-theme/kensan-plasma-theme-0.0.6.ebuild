# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="KDE Plasma 6 dual Global Themes (Ivory Bone & Amber / Charred Bone & Petroleum) and Konsole profiles"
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
	# Legacy 0.0.3 Dark-Teal Look-and-Feel preserved for backward compatibility
	local lnf_legacy="/usr/share/plasma/look-and-feel/org.kensanlinux.binsui.desktop"
	insinto "${lnf_legacy}"
	doins "${FILESDIR}/metadata.json"
	insinto "${lnf_legacy}/contents"
	doins "${FILESDIR}/defaults"
	insinto "${lnf_legacy}/contents/splash"
	doins "${FILESDIR}/Splash.qml"
	insinto "${lnf_legacy}/contents/layouts"
	doins "${FILESDIR}/org.kde.plasma.desktop-layout.js"

	# 0.0.6 Default Light Look-and-Feel: Ivory Bone & Amber (Белоснежная кость и янтарь)
	local lnf_ivory="/usr/share/plasma/look-and-feel/org.kensanlinux.ivory-bone.desktop"
	insinto "${lnf_ivory}"
	doins "${FILESDIR}/ivory-bone/metadata.json"
	insinto "${lnf_ivory}/contents"
	doins "${FILESDIR}/ivory-bone/defaults"
	insinto "${lnf_ivory}/contents/splash"
	doins "${FILESDIR}/ivory-bone/Splash.qml"
	insinto "${lnf_ivory}/contents/layouts"
	doins "${FILESDIR}/ivory-bone/org.kde.plasma.desktop-layout.js"

	# 0.0.6 Dark Look-and-Feel: Charred Bone & Petroleum (Обугленная кость и нефть)
	local lnf_charred="/usr/share/plasma/look-and-feel/org.kensanlinux.charred-bone.desktop"
	insinto "${lnf_charred}"
	doins "${FILESDIR}/charred-bone/metadata.json"
	insinto "${lnf_charred}/contents"
	doins "${FILESDIR}/charred-bone/defaults"
	insinto "${lnf_charred}/contents/splash"
	doins "${FILESDIR}/charred-bone/Splash.qml"
	insinto "${lnf_charred}/contents/layouts"
	doins "${FILESDIR}/charred-bone/org.kde.plasma.desktop-layout.js"

	# KDE Color Schemes
	insinto /usr/share/color-schemes
	doins "${FILESDIR}/KensanDark.colors"
	doins "${FILESDIR}/KensanIvoryBone.colors"
	doins "${FILESDIR}/KensanCharredBone.colors"

	# Konsole Color Schemes and Profiles
	insinto /usr/share/konsole
	doins "${FILESDIR}/Kensan.colorscheme"
	doins "${FILESDIR}/Kensan.profile"
	doins "${FILESDIR}/KensanIvoryBone.colorscheme"
	doins "${FILESDIR}/KensanIvoryBone.profile"
	doins "${FILESDIR}/KensanCharredBone.colorscheme"
	doins "${FILESDIR}/KensanCharredBone.profile"
}

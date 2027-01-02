# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Ossa 0.0.7 dual material design system (Ossa Alba & Ossa Nigra) for KDE Plasma 6, Kvantum, GTK 4, Hyprland, Quickshell, and terminals"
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
	# Legacy 0.0.3 & 0.0.6 Look-and-Feel preserved for backward compatibility
	local lnf_legacy="/usr/share/plasma/look-and-feel/org.kensanlinux.binsui.desktop"
	insinto "${lnf_legacy}"
	doins "${FILESDIR}/metadata.json"
	insinto "${lnf_legacy}/contents"
	doins "${FILESDIR}/defaults"
	insinto "${lnf_legacy}/contents/splash"
	doins "${FILESDIR}/Splash.qml"
	insinto "${lnf_legacy}/contents/layouts"
	doins "${FILESDIR}/org.kde.plasma.desktop-layout.js"

	local lnf_ivory="/usr/share/plasma/look-and-feel/org.kensanlinux.ivory-bone.desktop"
	insinto "${lnf_ivory}"
	doins "${FILESDIR}/ivory-bone/metadata.json"
	insinto "${lnf_ivory}/contents"
	doins "${FILESDIR}/ivory-bone/defaults"
	insinto "${lnf_ivory}/contents/splash"
	doins "${FILESDIR}/ivory-bone/Splash.qml"
	insinto "${lnf_ivory}/contents/layouts"
	doins "${FILESDIR}/ivory-bone/org.kde.plasma.desktop-layout.js"

	local lnf_charred="/usr/share/plasma/look-and-feel/org.kensanlinux.charred-bone.desktop"
	insinto "${lnf_charred}"
	doins "${FILESDIR}/charred-bone/metadata.json"
	insinto "${lnf_charred}/contents"
	doins "${FILESDIR}/charred-bone/defaults"
	insinto "${lnf_charred}/contents/splash"
	doins "${FILESDIR}/charred-bone/Splash.qml"
	insinto "${lnf_charred}/contents/layouts"
	doins "${FILESDIR}/charred-bone/org.kde.plasma.desktop-layout.js"

	# 0.0.7 Default Light Look-and-Feel: Ossa Alba (Белоснежная кость и янтарь)
	local lnf_alba="/usr/share/plasma/look-and-feel/org.kensanlinux.ossa-alba.desktop"
	insinto "${lnf_alba}"
	doins "${FILESDIR}/ossa-alba/metadata.json"
	insinto "${lnf_alba}/contents"
	doins "${FILESDIR}/ossa-alba/defaults"
	insinto "${lnf_alba}/contents/splash"
	doins "${FILESDIR}/ossa-alba/Splash.qml"
	insinto "${lnf_alba}/contents/layouts"
	doins "${FILESDIR}/ossa-alba/org.kde.plasma.desktop-layout.js"

	# 0.0.7 Dark Look-and-Feel: Ossa Nigra (Обугленная кость и нефть)
	local lnf_nigra="/usr/share/plasma/look-and-feel/org.kensanlinux.ossa-nigra.desktop"
	insinto "${lnf_nigra}"
	doins "${FILESDIR}/ossa-nigra/metadata.json"
	insinto "${lnf_nigra}/contents"
	doins "${FILESDIR}/ossa-nigra/defaults"
	insinto "${lnf_nigra}/contents/splash"
	doins "${FILESDIR}/ossa-nigra/Splash.qml"
	insinto "${lnf_nigra}/contents/layouts"
	doins "${FILESDIR}/ossa-nigra/org.kde.plasma.desktop-layout.js"

	# KDE Color Schemes
	insinto /usr/share/color-schemes
	doins "${FILESDIR}/KensanDark.colors"
	doins "${FILESDIR}/KensanIvoryBone.colors"
	doins "${FILESDIR}/KensanCharredBone.colors"
	doins "${FILESDIR}/OssaAlba.colors"
	doins "${FILESDIR}/OssaNigra.colors"

	# Konsole Color Schemes and Profiles
	insinto /usr/share/konsole
	doins "${FILESDIR}/Kensan.colorscheme"
	doins "${FILESDIR}/Kensan.profile"
	doins "${FILESDIR}/KensanIvoryBone.colorscheme"
	doins "${FILESDIR}/KensanIvoryBone.profile"
	doins "${FILESDIR}/KensanCharredBone.colorscheme"
	doins "${FILESDIR}/KensanCharredBone.profile"
	doins "${FILESDIR}/OssaAlba.colorscheme"
	doins "${FILESDIR}/OssaAlba.profile"
	doins "${FILESDIR}/OssaNigra.colorscheme"
	doins "${FILESDIR}/OssaNigra.profile"

	# Kvantum themes
	insinto /usr/share/Kvantum/OssaAlba
	doins "${FILESDIR}/OssaAlba.kvconfig"
	insinto /usr/share/Kvantum/OssaNigra
	doins "${FILESDIR}/OssaNigra.kvconfig"

	# Single source of truth tokens, GTK 4 CSS, Hyprland, Quickshell shader, Ghostty & Foot palettes
	insinto /usr/share/kensan/ossa
	doins "${FILESDIR}/tokens.json"
	doins "${FILESDIR}/ossa-alba-gtk4.css"
	doins "${FILESDIR}/ossa-nigra-gtk4.css"
	doins "${FILESDIR}/hyprland-ossa-alba.conf"
	doins "${FILESDIR}/hyprland-ossa-nigra.conf"
	doins "${FILESDIR}/oil_sheen.frag"
	doins "${FILESDIR}/ghostty-ossa-alba"
	doins "${FILESDIR}/ghostty-ossa-nigra"
	doins "${FILESDIR}/foot-ossa-alba.ini"
	doins "${FILESDIR}/foot-ossa-nigra.ini"
}

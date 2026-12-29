# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit xdg

DESCRIPTION="Official vector icons, wallpapers, and visual artwork for Kensan Linux"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

src_install() {
	insinto /usr/share/icons/hicolor/scalable/apps
	doins "${FILESDIR}/kensan-logo.svg"
	doins "${FILESDIR}/kensan-browser.svg"

	insinto /usr/share/kensan/artwork
	doins "${FILESDIR}/kensan-logo.svg"
	doins "${FILESDIR}/kensan-browser.svg"
	doins "${FILESDIR}/falkon-speeddial-bg.svg"
	doins "${FILESDIR}/sddm-bg.svg"

	insinto /usr/share/wallpapers/KensanBinsui
	doins "${FILESDIR}/wallpaper-metadata.json"
	mv "${ED}/usr/share/wallpapers/KensanBinsui/wallpaper-metadata.json" \
		"${ED}/usr/share/wallpapers/KensanBinsui/metadata.json" || die

	insinto /usr/share/wallpapers/KensanBinsui/contents/images
	newins "${FILESDIR}/wallpaper-3840x2160.svg" 3840x2160.svg
	newins "${FILESDIR}/wallpaper-3840x2160.svg" 1920x1080.svg
}

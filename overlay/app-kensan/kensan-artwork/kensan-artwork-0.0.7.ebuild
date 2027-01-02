# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit xdg

DESCRIPTION="Official vector icons, Ossa Alba & Ossa Nigra wallpapers, and visual artwork for Kensan Linux 0.0.7"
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

	# Legacy 0.0.3 & 0.0.6 wallpapers preserved for backward compatibility
	insinto /usr/share/wallpapers/KensanBinsui
	newins "${FILESDIR}/wallpaper-metadata.json" metadata.json
	insinto /usr/share/wallpapers/KensanBinsui/contents/images
	newins "${FILESDIR}/wallpaper-3840x2160.svg" 3840x2160.svg
	newins "${FILESDIR}/wallpaper-3840x2160.svg" 1920x1080.svg

	insinto /usr/share/wallpapers/KensanIvoryBone
	newins "${FILESDIR}/wallpaper-ivory-bone-metadata.json" metadata.json
	insinto /usr/share/wallpapers/KensanIvoryBone/contents/images
	newins "${FILESDIR}/wallpaper-ivory-bone-3840x2160.svg" 3840x2160.svg
	newins "${FILESDIR}/wallpaper-ivory-bone-3840x2160.svg" 1920x1080.svg

	insinto /usr/share/wallpapers/KensanCharredBone
	newins "${FILESDIR}/wallpaper-charred-bone-metadata.json" metadata.json
	insinto /usr/share/wallpapers/KensanCharredBone/contents/images
	newins "${FILESDIR}/wallpaper-charred-bone-3840x2160.svg" 3840x2160.svg
	newins "${FILESDIR}/wallpaper-charred-bone-3840x2160.svg" 1920x1080.svg

	# 0.0.7 Light Theme: Ossa Alba (Белоснежная кость и янтарь)
	insinto /usr/share/wallpapers/OssaAlba
	newins "${FILESDIR}/wallpaper-ossa-alba-metadata.json" metadata.json
	insinto /usr/share/wallpapers/OssaAlba/contents/images
	newins "${FILESDIR}/wallpaper-ossa-alba-3840x2160.svg" 3840x2160.svg
	newins "${FILESDIR}/wallpaper-ossa-alba-3840x2160.svg" 1920x1080.svg

	# 0.0.7 Dark Theme: Ossa Nigra (Обугленная кость и нефть)
	insinto /usr/share/wallpapers/OssaNigra
	newins "${FILESDIR}/wallpaper-ossa-nigra-metadata.json" metadata.json
	insinto /usr/share/wallpapers/OssaNigra/contents/images
	newins "${FILESDIR}/wallpaper-ossa-nigra-3840x2160.svg" 3840x2160.svg
	newins "${FILESDIR}/wallpaper-ossa-nigra-3840x2160.svg" 1920x1080.svg
}

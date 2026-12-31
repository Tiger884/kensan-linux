# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit python-any-r1

DESCRIPTION="Dark-teal Kensan Linux GRUB2 graphical boot menu theme"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

BDEPEND="
	${PYTHON_DEPS}
	media-fonts/jetbrains-mono
	media-fonts/noto
	sys-boot/grub[truetype]
"
RDEPEND="
	sys-boot/grub[truetype]
"

src_compile() {
	local out="${WORKDIR}/theme"
	mkdir -p "${out}" || die

	"${EPYTHON}" "${FILESDIR}/gen_grub_assets.py" "${out}" || die

	grub-mkfont -s 22 -n "Kensan Sans" \
		-o "${out}/kensan-sans-22.pf2" \
		"${BROOT}/usr/share/fonts/noto/NotoSans-Regular.ttf" || die

	grub-mkfont -s 28 -n "Kensan Sans" \
		-o "${out}/kensan-sans-bold-28.pf2" \
		"${BROOT}/usr/share/fonts/noto/NotoSans-Bold.ttf" || die

	grub-mkfont -s 18 -n "Kensan Mono" \
		-o "${out}/kensan-mono-18.pf2" \
		"${BROOT}/usr/share/fonts/jetbrains-mono/JetBrainsMono-Regular.ttf" || die
}

src_install() {
	insinto /usr/share/grub/themes/kensan
	doins "${FILESDIR}/theme.txt"
	doins "${WORKDIR}"/theme/*.png
	doins "${WORKDIR}"/theme/*.pf2
}

pkg_postinst() {
	elog "Kensan GRUB2 theme installed to /usr/share/grub/themes/kensan/theme.txt"
	elog "To activate, set in /etc/default/grub:"
	elog "  GRUB_THEME=\"/usr/share/grub/themes/kensan/theme.txt\""
	elog "and regenerate your GRUB config:"
	elog "  grub-mkconfig -o /boot/grub/grub.cfg"
}

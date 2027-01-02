# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit python-any-r1

DESCRIPTION="Ossa Nigra Plymouth boot splash theme and OpenRC DRM handoff for Kensan Linux 0.0.7"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

BDEPEND="${PYTHON_DEPS}"
RDEPEND="
	>=app-kensan/kensan-artwork-0.0.7
	sys-boot/plymouth[drm,pango,udev,-gtk]
	sys-boot/plymouth-openrc-plugin
"

src_compile() {
	"${EPYTHON}" "${FILESDIR}/gen_plymouth_assets.py" "${WORKDIR}/assets" || die
}

src_install() {
	insinto /usr/share/plymouth/themes/kensan
	doins "${FILESDIR}/kensan.plymouth"
	doins "${FILESDIR}/kensan.script"
	doins "${WORKDIR}"/assets/*.png

	newinitd "${FILESDIR}/kensan-plymouth-quit.initd" kensan-plymouth-quit
}

pkg_postinst() {
	elog "Kensan 0.0.7 (Ossa Nigra) Plymouth theme installed to /usr/share/plymouth/themes/kensan."
	elog "Regenerate your initramfs / UKI to embed the updated splash:"
	elog "  emerge --config sys-kernel/gentoo-kernel-bin"
	elog "  (or: dracut --regenerate-all --force)"
}

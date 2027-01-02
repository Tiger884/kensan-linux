# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit optfeature python-single-r1

DESCRIPTION="Central CLI orchestrator for Kensan Linux 0.0.7 (sync, build, profile, audit, shortcuts, Ossa theme)"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"
IUSE="eix"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

RDEPEND="
	${PYTHON_DEPS}
	>=app-kensan/kensan-lib-0.0.4[${PYTHON_SINGLE_USEDEP}]
	app-admin/eselect
	app-portage/gentoolkit
	app-portage/portage-utils
	sys-apps/portage
	eix? ( app-portage/eix )
"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_doscript "${FILESDIR}/kensan"

	exeinto /etc/portage/postsync.d
	doexe "${FILESDIR}/50-kensan-eix"
}

pkg_postinst() {
	optfeature "fast package search and post-sync diff summaries (eix-diff)" app-portage/eix
	optfeature "Zero-Brick kernel upgrades and verification" app-kensan/tansetsu
	optfeature "declarative KDE Plasma 6 Wayland shortcuts management (kensan shortcuts)" app-kensan/kensan-shortcuts
	optfeature "Ossa Alba & Ossa Nigra Plasma 6 global themes (kensan theme)" app-kensan/kensan-plasma-theme
}

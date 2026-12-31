# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit optfeature python-single-r1

DESCRIPTION="Kensan Linux safe cache, orphan dependency, tmpdir, and chroot cleaner"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"
IUSE="kernels"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

RDEPEND="
	${PYTHON_DEPS}
	~app-kensan/kensan-lib-${PV}[${PYTHON_SINGLE_USEDEP}]
	app-portage/gentoolkit
	sys-apps/portage
	sys-apps/util-linux
	kernels? (
		app-admin/eclean-kernel[zstd]
		>=app-kensan/tansetsu-${PV}[${PYTHON_SINGLE_USEDEP}]
	)
"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_doscript "${FILESDIR}/nagura"
}

pkg_postinst() {
	optfeature "automated Zero-Brick kernel cleanup (nagura kernels)" app-kensan/tansetsu
}

# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit optfeature python-single-r1

DESCRIPTION="Kensan Linux overlay manager, repository slicer, and user-patch tool"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

RDEPEND="
	${PYTHON_DEPS}
	~app-kensan/kensan-lib-${PV}[${PYTHON_SINGLE_USEDEP}]
	app-eselect/eselect-repository[git]
	app-portage/flaggie
	dev-vcs/git
	sys-apps/portage
"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_doscript "${FILESDIR}/tagane"
}

pkg_postinst() {
	optfeature "static ebuild QA linting on developer hosts" dev-util/pkgcheck dev-util/pkgdev
}

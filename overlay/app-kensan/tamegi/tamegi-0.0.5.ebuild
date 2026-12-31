# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit optfeature python-single-r1

DESCRIPTION="Kensan Linux system diagnostics and integrity doctor"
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
	app-admin/restart-services
	app-misc/pax-utils
	app-portage/flaggie
	app-portage/gentoolkit
	app-portage/portage-utils
	sys-apps/portage
	eix? ( app-portage/eix )
"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_doscript "${FILESDIR}/tamegi"
}

pkg_postinst() {
	optfeature "obsolete /etc/portage/package.* auditing (eix -T)" app-portage/eix
	optfeature "ELF VDB consistency verification" app-portage/recover-broken-vdb
	optfeature "kernel and bootloader pre-flight checks" app-kensan/tansetsu
	optfeature "KDE Plasma 6 Wayland global shortcuts integrity audit" app-kensan/kensan-shortcuts
}

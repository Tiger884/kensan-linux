# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit optfeature

DESCRIPTION="Build Host meta-package for Kensan Linux overlay QA and release engineering"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"

LICENSE="metapackage"
SLOT="0"
KEYWORDS="amd64"
IUSE="ccache"

RDEPEND="
	dev-util/pkgcheck
	dev-util/pkgdev
	sys-apps/pkgcore
	ccache? ( dev-util/ccache )
"

pkg_postinst() {
	optfeature "reproducible stage3/stage4 and LiveISO image building (hizukuri in v0.0.3+)" dev-util/catalyst
}

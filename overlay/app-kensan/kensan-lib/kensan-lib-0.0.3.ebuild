# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit python-single-r1

DESCRIPTION="Shared Python stdlib runtime library for Kensan Linux CLI utilities"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

RDEPEND="${PYTHON_DEPS}"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_domodule "${FILESDIR}/kensan_lib"
	dosym -r "$(python_get_sitedir)/kensan_lib" /usr/lib/kensan
}

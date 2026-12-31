# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit optfeature python-single-r1

DESCRIPTION="Kensan Linux CPU_FLAGS_X86/CFLAGS profiler, toolchain auditor, and benchmark runner"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"
IUSE="benchmarks"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

RDEPEND="
	${PYTHON_DEPS}
	~app-kensan/kensan-lib-${PV}[${PYTHON_SINGLE_USEDEP}]
	app-misc/resolve-march-native
	app-portage/cpuid2cpuflags
	sys-apps/util-linux
	sys-devel/binutils
	benchmarks? (
		app-benchmarks/stress-ng
		sys-apps/dmidecode
	)
"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_doscript "${FILESDIR}/uchigumo"
}

pkg_postinst() {
	optfeature "CPU, memory, and I/O benchmarking (uchigumo bench)" app-benchmarks/stress-ng sys-apps/dmidecode
	optfeature "headless NUMA and cache topology inspection" "sys-apps/hwloc[-X,-cairo]"
}

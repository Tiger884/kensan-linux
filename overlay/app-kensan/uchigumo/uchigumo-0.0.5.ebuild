# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit optfeature python-single-r1

DESCRIPTION="Kensan Linux CPU_FLAGS_X86/CFLAGS profiler, hardware detector, and benchmark runner"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"
IUSE="benchmarks +polkit"
REQUIRED_USE="${PYTHON_REQUIRED_USE}"

RDEPEND="
	${PYTHON_DEPS}
	>=app-kensan/kensan-lib-0.0.4[${PYTHON_SINGLE_USEDEP}]
	app-misc/resolve-march-native
	app-portage/cpuid2cpuflags
	sys-apps/util-linux
	sys-devel/binutils
	benchmarks? (
		app-benchmarks/stress-ng
		sys-apps/dmidecode
	)
	polkit? ( sys-auth/polkit )
"
BDEPEND="${PYTHON_DEPS}"

src_install() {
	python_doscript "${FILESDIR}/uchigumo"

	# Direct non-symlink helper for Polkit (avoids Gentoo bug #961117 pkexec + python-exec2)
	if use polkit; then
		exeinto /usr/libexec/kensan
		newexe "${FILESDIR}/uchigumo-helper.py" uchigumo-helper
		sed -i "1s|^#!.*|#!/usr/bin/${EPYTHON}|" "${ED}/usr/libexec/kensan/uchigumo-helper" || die

		insinto /usr/share/polkit-1/actions
		doins "${FILESDIR}/org.kensanlinux.uchigumo.policy"
	fi
}

pkg_postinst() {
	optfeature "CPU, memory, and I/O benchmarking (uchigumo bench)" app-benchmarks/stress-ng sys-apps/dmidecode
	optfeature "headless NUMA and cache topology inspection" "sys-apps/hwloc[-X,-cairo]"
}

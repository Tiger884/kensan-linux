# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Canonical Target OS meta-package for Kensan Linux 0.0.4 (opt-in LTO/PGO & tansetsu)"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"

LICENSE="metapackage"
SLOT="0"
KEYWORDS="amd64"
IUSE="+desktop eix +nagura +polkit +tagane +tamegi +uchigumo uki"

RDEPEND="
	~app-kensan/kensan-lib-${PV}
	~app-kensan/kensan-${PV}[eix?]
	>=app-kensan/tansetsu-${PV}[openrc,polkit?]
	~app-kensan/kensan-hardware-${PV}
	desktop? ( >=app-kensan/kensan-desktop-meta-0.0.3 )
	eix? ( app-portage/eix )
	nagura? ( ~app-kensan/nagura-${PV} )
	tagane? ( >=app-kensan/tagane-0.0.3 )
	tamegi? ( ~app-kensan/tamegi-${PV}[eix?] )
	uchigumo? ( ~app-kensan/uchigumo-${PV} )
	uki? (
		sys-apps/systemd-utils[boot,kernel-install]
		sys-kernel/dracut[-asciidoctor,-dracut-cpio,-systemd]
		sys-kernel/installkernel[dracut,uki,-efistub]
	)
"

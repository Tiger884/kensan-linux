# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Canonical Target OS meta-package for Kensan Linux 0.0.3 (Desktop Edition & CLI suite)"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"

LICENSE="metapackage"
SLOT="0"
KEYWORDS="amd64"
IUSE="+desktop eix +nagura +tagane +tamegi +uchigumo uki"

RDEPEND="
	~app-kensan/kensan-lib-${PV}
	~app-kensan/kensan-${PV}[eix?]
	desktop? ( ~app-kensan/kensan-desktop-meta-${PV} )
	eix? ( app-portage/eix )
	nagura? ( ~app-kensan/nagura-${PV} )
	tagane? ( ~app-kensan/tagane-${PV} )
	tamegi? ( ~app-kensan/tamegi-${PV}[eix?] )
	uchigumo? ( ~app-kensan/uchigumo-${PV} )
	uki? (
		sys-apps/systemd-utils[boot,kernel-install]
		sys-kernel/dracut[-asciidoctor,-dracut-cpio,-systemd]
		sys-kernel/installkernel[dracut,uki,-efistub]
	)
"

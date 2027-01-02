# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Canonical Target OS meta-package for Kensan Linux 0.0.7 (Ossa Alba & Ossa Nigra design system, Chrome Qt6, Wayland shortcuts)"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"

LICENSE="metapackage"
SLOT="0"
KEYWORDS="amd64"
IUSE="+desktop eix +nagura +polkit +tagane +tamegi +uchigumo uki"

RDEPEND="
	>=app-kensan/kensan-lib-0.0.4
	~app-kensan/kensan-${PV}[eix?]
	>=app-kensan/tansetsu-0.0.4[openrc,polkit?]
	>=app-kensan/kensan-hardware-0.0.5
	desktop? (
		~app-kensan/kensan-desktop-meta-${PV}
		>=app-kensan/kensan-shortcuts-0.0.6
	)
	eix? ( app-portage/eix )
	nagura? ( >=app-kensan/nagura-0.0.4 )
	tagane? ( >=app-kensan/tagane-0.0.4 )
	tamegi? ( >=app-kensan/tamegi-0.0.5[eix?] )
	uchigumo? ( >=app-kensan/uchigumo-0.0.5 )
	uki? (
		sys-apps/systemd-utils[boot,kernel-install]
		sys-kernel/dracut[-asciidoctor,-dracut-cpio,-systemd]
		sys-kernel/installkernel[dracut,uki,-efistub]
	)
"

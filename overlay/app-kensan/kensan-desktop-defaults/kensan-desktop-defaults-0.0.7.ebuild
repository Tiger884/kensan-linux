# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="XDG cascade defaults (Ossa Alba default, portal routing), KInfoCenter branding, Polkit rules, and fontconfig for Kensan Linux 0.0.7"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

RDEPEND="
	~app-kensan/kensan-artwork-${PV}
	~app-kensan/kensan-plasma-theme-${PV}
	sys-auth/polkit
"

src_install() {
	doenvd "${FILESDIR}/90kensan-xdg"

	insinto /usr/share/kensan-defaults/xdg
	newins "${FILESDIR}/kdeglobals-0.0.7" kdeglobals
	newins "${FILESDIR}/plasmarc-0.0.7" plasmarc
	newins "${FILESDIR}/ksplashrc-0.0.7" ksplashrc
	newins "${FILESDIR}/konsolerc-0.0.7" konsolerc
	doins "${FILESDIR}/kwinrc"
	doins "${FILESDIR}/kxkbrc"
	doins "${FILESDIR}/kcminputrc"
	doins "${FILESDIR}/kcm-about-distrorc"

	insinto /usr/share/xdg-desktop-portal
	doins "${FILESDIR}/portals.conf"

	insinto /usr/share/kensan-defaults/xdg/autostart
	doins "${FILESDIR}/gentoo-pipewire-launcher.desktop"
	newins "${FILESDIR}/gentoo-pipewire-launcher.desktop" pipewire.desktop

	exeinto /usr/libexec/kensan
	doexe "${FILESDIR}/kinfocenter-profile"

	insinto /usr/share/polkit-1/rules.d
	doins "${FILESDIR}/50-kensan-desktop.rules"

	insinto /usr/share/polkit-1/actions
	doins "${FILESDIR}/org.kensanlinux.policy"

	insinto /usr/share/fontconfig/conf.avail
	doins "${FILESDIR}/65-kensan-fonts.conf"
	dodir /etc/fonts/conf.d
	dosym ../../../usr/share/fontconfig/conf.avail/65-kensan-fonts.conf \
		/etc/fonts/conf.d/65-kensan-fonts.conf

	# Ensure newly created desktop users inherit deterministic OpenRC user services
	dodir /etc/skel/.config/rc/runlevels/default
	local usvc
	for usvc in dbus pipewire pipewire-pulse wireplumber; do
		dosym "/etc/user/init.d/${usvc}" "/etc/skel/.config/rc/runlevels/default/${usvc}"
	done

	# Default GTK 4 Ossa Alba CSS symlink for new users
	dodir /etc/skel/.config/gtk-4.0
	dosym /usr/share/kensan/ossa/ossa-alba-gtk4.css /etc/skel/.config/gtk-4.0/gtk.css
}

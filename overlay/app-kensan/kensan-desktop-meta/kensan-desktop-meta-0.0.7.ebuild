# Copyright 2026-2027 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Canonical KDE Plasma 6 Wayland OpenRC desktop stack meta-package for Kensan Linux 0.0.7 (Ossa)"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"

LICENSE="metapackage"
SLOT="0"
KEYWORDS="amd64"
IUSE="+chrome falkon +libreoffice +plymouth"

RDEPEND="
	~app-kensan/kensan-artwork-${PV}
	~app-kensan/kensan-desktop-defaults-${PV}
	~app-kensan/kensan-plasma-theme-${PV}
	>=app-kensan/kensan-sddm-theme-0.0.7

	kde-plasma/plasma-meta:6[bluetooth,cups,display-manager,elogind,kwallet,networkmanager,pulseaudio,sddm,xwayland,-firewall,-systemd]
	kde-plasma/plasma-systemmonitor:6
	kde-plasma/polkit-kde-agent:6
	kde-plasma/print-manager:6
	kde-plasma/spectacle:6
	kde-plasma/xdg-desktop-portal-kde:6
	kde-frameworks/kholidays:6

	gui-apps/sddm[elogind,-systemd]
	>=gui-apps/sddm-gentoo-config-0-r2[kwin,-systemd]
	gui-libs/display-manager-init

	media-libs/mesa[opengl,proprietary-codecs,vulkan,wayland,zstd]
	media-video/pipewire[bluetooth,elogind,pipewire-alsa,sound-server]
	media-video/wireplumber[elogind,-system-service,-systemd]

	sys-apps/dbus[elogind]
	sys-auth/elogind[pam]
	sys-auth/polkit[elogind,kde,pam,-systemd]
	net-misc/networkmanager[bluetooth,elogind,policykit,wifi,-dhcpcd,-systemd]
	net-wireless/bluez
	sys-power/upower
	sys-fs/udisks:2[acl,daemon,elogind,introspection,-systemd]
	sys-fs/dosfstools
	sys-fs/exfatprogs
	sys-fs/ntfs3g

	net-dns/avahi[mdnsresponder-compat]
	net-print/cups[acl,dbus,pam,usb,-systemd]
	net-print/cups-filters
	net-print/cups-meta
	x11-misc/xdg-user-dirs

	plymouth? (
		>=app-kensan/kensan-plymouth-theme-0.0.7
		sys-boot/plymouth[drm,pango,udev,-gtk]
		sys-boot/plymouth-openrc-plugin
	)

	media-fonts/jetbrains-mono
	media-fonts/liberation-fonts
	media-fonts/noto
	media-fonts/noto-emoji

	kde-apps/ark:6[zip]
	app-arch/7zip[symlink]
	app-arch/unzip
	app-arch/zip
	app-arch/zstd
	kde-apps/dolphin:6
	kde-apps/ffmpegthumbs:6
	kde-apps/gwenview:6[annotate,mpris]
	kde-apps/kate:6
	kde-apps/kate-addons:6
	kde-apps/kcalc:6
	kde-apps/kolourpaint:6
	kde-apps/konsole:6[X]
	kde-apps/okular:6[epub,markdown,pdf,postscript,tiff]
	kde-apps/thumbnailers:6
	kde-misc/kclock
	kde-misc/kdeconnect:6[pulseaudio]
	media-sound/elisa[mpris]
	media-video/haruna

	chrome? (
		~app-kensan/kensan-chrome-branding-${PV}
		www-client/google-chrome[qt6]
	)

	falkon? (
		>=app-kensan/kensan-falkon-branding-0.0.3
		dev-qt/qtwebengine:6[-bindist,opengl,pdfium,pulseaudio,screencast,system-icu,vaapi,vulkan,widgets]
		www-client/falkon[dbus,kde]
	)

	libreoffice? (
		app-office/libreoffice[cups,dbus,kde,pdfimport,qt6]
		app-office/libreoffice-l10n
	)
"

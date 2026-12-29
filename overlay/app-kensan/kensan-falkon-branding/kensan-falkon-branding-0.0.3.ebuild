# Copyright 2026 Kensan Linux Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

PYTHON_COMPAT=( python3_{12..14} )

inherit python-any-r1 xdg

DESCRIPTION="Declarative Kensan dark-teal theme, startpage, XDG launcher, and skel profile for Falkon"
HOMEPAGE="https://github.com/Tiger884/kensan-linux"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="amd64"

BDEPEND="${PYTHON_DEPS}"
RDEPEND="
	~app-kensan/kensan-artwork-${PV}
	www-client/falkon
"

src_compile() {
	"${EPYTHON}" - "${WORKDIR}/theme.png" <<-'PY' || die
		import struct, sys, zlib
		w, h = 180, 110
		raw = bytearray()
		for y in range(h):
		    raw.append(0)
		    for x in range(w):
		        if y < 24:
		            raw.extend((11, 20, 23, 255))
		        elif y == 24:
		            raw.extend((0, 184, 196, 255))
		        elif y < 44:
		            raw.extend((17, 30, 34, 255))
		        else:
		            raw.extend((14, 24, 28, 255))
		def chunk(t, d):
		    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
		png = (
		    b"\x89PNG\r\n\x1a\n"
		    + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
		    + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
		    + chunk(b"IEND", b"")
		)
		open(sys.argv[1], "wb").write(png)
	PY
}

src_install() {
	insinto /usr/share/falkon/themes/kensan
	doins "${FILESDIR}/metadata.desktop"
	doins "${FILESDIR}/main.css"
	doins "${FILESDIR}/linux.css"
	doins "${FILESDIR}/rtl.css"
	doins "${WORKDIR}/theme.png"

	insinto /usr/share/falkon/themes/kensan/images
	doins "${FILESDIR}/tab-active-dot.svg"

	insinto /usr/share/kensan/startpage
	doins "${FILESDIR}/index.html"

	insinto /usr/share/kensan-defaults/share/applications
	doins "${FILESDIR}/org.kde.falkon.desktop"

	insinto /etc/skel/.config/falkon/profiles
	doins "${FILESDIR}/profiles.ini"

	insinto /etc/skel/.config/falkon/profiles/default
	doins "${FILESDIR}/settings.ini"
	doins "${FILESDIR}/bookmarks.json"
}

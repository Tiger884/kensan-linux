# Kensan Linux

Gentoo-based Linux distribution with OpenRC, a custom Portage overlay, Catalyst stage4 specs, and declarative system tooling.

## Repository Structure

- `catalyst/` — Catalyst Portage configuration (`portage_confdir`)
- `overlay/` — Custom Portage overlay (`app-kensan`, `profiles`, `sets`, `metadata`, `sets.conf`)
- `rootfs/` — Base root filesystem overlays (`etc/`, `root/`, `usr/`)
- `scripts/` — Image creation, chroot, and run helpers (`init-image.sh`, `apply.sh`, `chroot-exec.sh`, `run.sh`)
- `specs/` — Catalyst stage4 build specifications (`stage4-amd64-openrc-0.0.2.spec`, `stage4-amd64-openrc-0.0.3.spec`)
- `tests/` — Unit tests (`test_kensan_shortcuts.py`, `test_tansetsu.py`)

## Highlights

- **OpenRC-based Gentoo profiles** (`binsui/0.0.2`, `0.0.3`, `0.0.4`) with opt-in LTO/PGO and multicall coreutils
- **System tooling** including `tansetsu` (kernel manager), `uchigumo` (hardware DMI auto-detect and 3-level hierarchy: family → series → model), and `kensan-shortcuts` (declarative Wayland shortcuts subsystem)
- **Desktop Edition** branding, SDDM defaults, and dark-teal GRUB2 theme (`app-kensan/kensan-grub-theme`)

## License

See repository settings or individual package files for license information.

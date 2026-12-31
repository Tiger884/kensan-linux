"""Unit tests for app-kensan/tansetsu-0.0.4 critical Zero-Brick invariants (no root required)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay/app-kensan/tansetsu/files"))

from tansetsu_lib.bootloader import validate_grub_cfg_text
from tansetsu_lib.detect import (
    classify_kernel_mode,
    inspect_mount,
    parse_fstab_mounts,
    parse_proc_mounts,
)
from tansetsu_lib.initramfs import verify_initramfs
from tansetsu_lib.models import KernelInfo, KernelMode
from tansetsu_lib.prune import plan_prune
from tansetsu_lib.state import load_state, mark_kernel_pending, mark_kernel_verified, set_kernel_pin


class TestTansetsuInvariants(unittest.TestCase):
    def test_mounts_and_ro_detection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            pm = p / "mounts"
            fs = p / "fstab"
            pm.write_text(
                "/dev/nvme0n1p4 / btrfs rw,noatime 0 0\n"
                "/dev/nvme0n1p1 /boot/efi vfat ro,umask=077 0 2\n",
                encoding="utf-8",
            )
            fs.write_text(
                "/dev/nvme0n1p4 / btrfs rw 0 0\n"
                "/dev/nvme0n1p1 /boot/efi vfat umask=077 0 2\n"
                "/dev/nvme0n1p2 /boot ext4 defaults 0 2\n",
                encoding="utf-8",
            )
            mounts = parse_proc_mounts(pm)
            fstab = parse_fstab_mounts(fs)

            efi = inspect_mount("/boot/efi", mounts, fstab)
            self.assertTrue(efi.mounted)
            self.assertFalse(efi.rw)

            boot = inspect_mount("/boot", mounts, fstab)
            self.assertFalse(boot.mounted)

    def test_dist_kernel_marker_classification(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            mods = Path(td) / "mods"
            vdb = Path(td) / "vdb"

            # Mode 1: dist-bin
            d1 = src / "linux-6.12.120-gentoo-dist"
            d1.mkdir(parents=True)
            (d1 / "dist-kernel").write_text("sys-kernel/gentoo-kernel-bin-6.12.120\n", encoding="utf-8")
            m1, atom1, _ = classify_kernel_mode("6.12.120-gentoo-dist", src_root=src, modules_root=mods, vdb_root=vdb)
            self.assertEqual(m1, KernelMode.DIST_BIN)
            self.assertEqual(atom1, "sys-kernel/gentoo-kernel-bin-6.12.120")

            # Mode 2: dist-src
            d2 = src / "linux-6.18.67-gentoo-dist"
            d2.mkdir(parents=True)
            (d2 / "dist-kernel").write_text("sys-kernel/gentoo-kernel-6.18.67\n", encoding="utf-8")
            m2, atom2, _ = classify_kernel_mode("6.18.67-gentoo-dist", src_root=src, modules_root=mods, vdb_root=vdb)
            self.assertEqual(m2, KernelMode.DIST_SRC)
            self.assertEqual(atom2, "sys-kernel/gentoo-kernel-6.18.67")

            # Mode 3: custom (no dist-kernel marker)
            d3 = src / "linux-6.18.67-gentoo-LtLatigo-xe"
            d3.mkdir(parents=True)
            m3, atom3, _ = classify_kernel_mode(
                "6.18.67-gentoo-LtLatigo-xe", src_root=src, modules_root=mods, vdb_root=vdb
            )
            self.assertEqual(m3, KernelMode.CUSTOM)
            self.assertIsNone(atom3)

    def test_lsinitrd_config_cross_verify(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cfg = Path(td) / ".config"
            cfg.write_text("CONFIG_BTRFS_FS=y\nCONFIG_BLK_DEV_NVME=m\n", encoding="utf-8")

            # btrfs is built-in (=y), nvme is module (=m) and present
            ok, _, errs = verify_initramfs(
                Path("/fake/initramfs.img"),
                required_drivers=["btrfs", "nvme"],
                kernel_config_path=cfg,
                lsinitrd_output="lib/modules/6.18/kernel/drivers/nvme/host/nvme.ko.zst\n",
            )
            self.assertTrue(ok)
            self.assertEqual(errs, [])

            # nvme missing from initramfs -> must fail
            ok2, _, errs2 = verify_initramfs(
                Path("/fake/initramfs.img"),
                required_drivers=["btrfs", "nvme"],
                kernel_config_path=cfg,
                lsinitrd_output="etc/os-release\n",
            )
            self.assertFalse(ok2)
            self.assertTrue(any("nvme" in e for e in errs2))

    def test_prune_protects_running_pinned_and_verified(self) -> None:
        kernels = [
            KernelInfo(kver="6.18.68-new", mode=KernelMode.CUSTOM, running=False, verified=False),
            KernelInfo(kver="6.18.67-cur", mode=KernelMode.CUSTOM, running=True, verified=True),
            KernelInfo(kver="6.18.63-pin", mode=KernelMode.CUSTOM, running=False, verified=True, pinned=True),
            KernelInfo(kver="6.18.62-old", mode=KernelMode.CUSTOM, running=False, verified=True),
        ]
        plan = plan_prune(keep=1, kernels=kernels, running_kernel="6.18.67-cur")
        self.assertEqual(plan.keep, 2)
        self.assertIn("6.18.67-cur", plan.to_keep)
        self.assertIn("6.18.63-pin", plan.to_keep)
        self.assertIn("6.18.62-old", plan.to_remove)

    def test_grub_cfg_validation(self) -> None:
        ok_empty, errs_empty = validate_grub_cfg_text("# empty\n", ["6.18.67"])
        self.assertFalse(ok_empty)
        self.assertGreaterEqual(len(errs_empty), 1)

        sample = "menuentry 'Kensan Linux 6.18.67' {\n  linux /boot/vmlinuz-6.18.67\n}\n"
        ok_valid, errs_valid = validate_grub_cfg_text(sample, ["6.18.67"])
        self.assertTrue(ok_valid)
        self.assertEqual(errs_valid, [])

        ok_missing, _ = validate_grub_cfg_text(sample, ["6.18.67", "6.18.68"])
        self.assertFalse(ok_missing)

    def test_atomic_state_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st_path = Path(td) / "state.json"
            lk_path = Path(td) / "tansetsu.lock"
            mark_kernel_pending("6.18.68", state_path=st_path, lock_path=lk_path)
            mark_kernel_verified("6.18.67", boot_id="boot-1", state_path=st_path, lock_path=lk_path)
            set_kernel_pin("6.18.63", True, state_path=st_path, lock_path=lk_path)
            loaded = load_state(st_path)
            self.assertEqual(loaded.verified_kernels.get("6.18.67"), "boot-1")
            self.assertIn("6.18.68", loaded.pending_kernels)
            self.assertIn("6.18.63", loaded.pinned_kernels)


if __name__ == "__main__":
    unittest.main()

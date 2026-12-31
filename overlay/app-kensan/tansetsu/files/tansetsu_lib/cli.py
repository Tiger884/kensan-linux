"""CLI entrypoint for tansetsu (Kensan Linux 0.0.4 kernel manager)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from . import VERSION
from .builder import execute_upgrade
from .detect import (
    classify_kernel_mode,
    detect_bootloader,
    detect_esp_path,
    detect_initramfs_backend,
    get_running_kernel,
    inspect_mount,
    list_kernel_config_fragments,
    parse_fstab_mounts,
    parse_proc_mounts,
    scan_installed_kernels,
)
from .initramfs import rebuild_initramfs
from .models import make_envelope
from .modules import find_external_module_packages, modules_need_rebuild
from .preflight import run_preflight
from .prune import execute_prune
from .state import get_boot_id, mark_kernel_verified, set_kernel_pin


def _emit(
    args: argparse.Namespace,
    command: str,
    ok: bool,
    exit_code: int,
    data: dict[str, Any],
    warnings: list[str] | None = None,
    errors: list[str] | None = None,
) -> int:
    warnings = warnings or []
    errors = errors or []
    if args.json or getattr(args, "json_stream", False):
        env = make_envelope(
            command,
            ok,
            exit_code,
            data,
            pretend=getattr(args, "pretend", False),
            warnings=warnings,
            errors=errors,
        )
        print(json.dumps(env, indent=None if getattr(args, "json_stream", False) else 2))
        return exit_code

    print(f"[tansetsu {VERSION}] {command}: {'OK' if ok else 'FAILED'}")
    if command == "status":
        print(f"  Running kernel : {data['running_kernel']} ({data['detected_mode']})")
        print(f"  Bootloader     : {data['bootloader']['kind']} ({data['bootloader'].get('config_path') or 'n/a'})")
        print(f"  Config frags   : {len(data.get('config_fragments', []))} in /etc/kernel/config.d/")
        print(f"  Reboot needed  : {'yes' if data['reboot_required'] else 'no'}")
        for k in data["kernels"]:
            tags = []
            if k["running"]:
                tags.append("running")
            if k["verified"]:
                tags.append("verified")
            else:
                tags.append("pending")
            if k["pinned"]:
                tags.append("pinned")
            print(f"  - {k['kver']} [{', '.join(tags)}]")
    elif command == "check":
        for f in data.get("findings", []):
            print(f"  [{f['severity'].upper()}] {f['code']}: {f['message']}")
    elif command in ("update", "prune"):
        plan = data.get("plan", {})
        for step in plan.get("steps", []):
            print(f"  -> {step}")
        if "to_keep" in plan:
            print(f"  Keep   : {', '.join(plan['to_keep']) or 'none'}")
            print(f"  Remove : {', '.join(plan['to_remove']) or 'none'}")
    for w in warnings:
        print(f"  WARNING: {w}", file=sys.stderr)
    for e in errors:
        print(f"  ERROR: {e}", file=sys.stderr)
    return exit_code


def _require_root(args: argparse.Namespace, command: str) -> int | None:
    if getattr(args, "pretend", False):
        return None
    if os.geteuid() != 0:
        return _emit(args, command, False, 20, {}, errors=[f"'{command}' requires root privileges (or Polkit)."])
    return None


def cmd_status(args: argparse.Namespace) -> int:
    running = get_running_kernel()
    state = mark_kernel_verified(running, persist=(os.geteuid() == 0))
    mode, _, _ = classify_kernel_mode(running)
    mounts_raw = parse_proc_mounts()
    fstab_raw = parse_fstab_mounts()
    esp = detect_esp_path(mounts_raw, fstab_raw)
    boot_m = inspect_mount("/boot", mounts_raw, fstab_raw)
    efi_m = inspect_mount(esp, mounts_raw, fstab_raw)
    bootloader = detect_bootloader(esp)
    backend = detect_initramfs_backend()
    kernels = scan_installed_kernels(state, esp_path=esp)
    ext_pkgs = find_external_module_packages()
    rebuild_needed = modules_need_rebuild(running, ext_pkgs)
    reboot_required = any(k.kver != running and k.kver in state.pending_kernels for k in kernels)

    data = {
        "running_kernel": running,
        "boot_id": get_boot_id(),
        "detected_mode": mode.value,
        "reboot_required": reboot_required,
        "mounts": {"boot": boot_m.to_dict(), "efi": efi_m.to_dict()},
        "bootloader": bootloader.to_dict(),
        "initramfs_backend": backend.to_dict(),
        "config_fragments": list_kernel_config_fragments(),
        "external_modules": {"packages": ext_pkgs, "rebuild_needed_for": rebuild_needed},
        "kernels": [k.to_dict() for k in kernels],
    }
    exit_code = 12 if rebuild_needed else (11 if reboot_required else 0)
    return _emit(args, "status", True, exit_code, data)


def cmd_check(args: argparse.Namespace) -> int:
    report = run_preflight(target_kver=args.target, strict=args.strict)
    exit_code = 0 if report.ok else 10
    return _emit(args, "check", report.ok, exit_code, report.to_dict(), report.warnings(), report.errors())


def cmd_update(args: argparse.Namespace) -> int:
    err = _require_root(args, "update")
    if err is not None:
        return err
    rc, data, warns, errs = execute_upgrade(
        pretend=args.pretend,
        mode_override=args.mode,
        source_dir=args.source_dir,
        rebuild_modules=args.rebuild_modules,
        update_boot=not args.no_bootloader,
        menuconfig=args.menuconfig,
    )
    return _emit(args, "update", rc == 0, rc, data, warns, errs)


def cmd_initramfs(args: argparse.Namespace) -> int:
    err = _require_root(args, "initramfs")
    if err is not None:
        return err
    kver = args.kver or get_running_kernel()
    res = rebuild_initramfs(kver, pretend=args.pretend, verify=not args.no_verify, force=args.force)
    ok = len(res.get("errors", [])) == 0
    return _emit(args, "initramfs", ok, 0 if ok else 1, res, res.get("warnings", []), res.get("errors", []))


def cmd_prune(args: argparse.Namespace) -> int:
    if args.pin or args.unpin:
        err = _require_root(args, "prune")
        if err is not None:
            return err
        if args.pin:
            set_kernel_pin(args.pin, True)
        if args.unpin:
            set_kernel_pin(args.unpin, False)
        return _emit(args, "prune", True, 0, {"pinned": args.pin, "unpinned": args.unpin})

    err = _require_root(args, "prune")
    if err is not None:
        return err
    rc, data, warns, errs = execute_prune(
        keep=args.keep,
        pretend=args.pretend,
        update_boot=not args.no_bootloader,
    )
    return _emit(args, "prune", rc == 0, rc, data, warns, errs)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tansetsu", description="Kensan Linux Zero-Brick kernel manager")
    p.add_argument("--version", action="version", version=f"tansetsu {VERSION}")
    p.add_argument("--json", action="store_true", help="Emit structured JSON output")
    p.add_argument("--json-stream", action="store_true", help="Emit single-line JSON Lines output for GUI helpers")
    p.add_argument("--pretend", action="store_true", help="Dry-run mode without mutating the system")
    p.add_argument("--verbose", action="store_true", help="Verbose diagnostic output")
    p.add_argument("--no-color", action="store_true", help="Disable ANSI color output")

    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show running kernel, mode, bootloader, and verified state")

    chk = sub.add_parser("check", help="Run pre-flight Zero-Brick readiness checks")
    chk.add_argument("--target", default=None, help="Target kernel version to audit")
    chk.add_argument("--strict", action="store_true", help="Treat warnings like cpio[libarchive] as failures")

    upd = sub.add_parser("update", help="Run Zero-Brick kernel upgrade pipeline")
    upd.add_argument("--mode", choices=["auto", "dist-bin", "dist-src", "custom"], default="auto")
    upd.add_argument("--rebuild-modules", choices=["auto", "always", "never"], default="auto")
    upd.add_argument("--no-bootloader", action="store_true")
    upd.add_argument("--menuconfig", action="store_true")
    upd.add_argument("--source-dir", default=None)

    ini = sub.add_parser("initramfs", help="Regenerate and verify initramfs/UKI")
    ini.add_argument("--kver", default=None)
    ini.add_argument("--force", action="store_true")
    ini.add_argument("--no-verify", action="store_true")

    prn = sub.add_parser("prune", help="Safely remove old kernels (keep >= 2)")
    prn.add_argument("--keep", type=int, default=2)
    prn.add_argument("--pin", default=None)
    prn.add_argument("--unpin", default=None)
    prn.add_argument("--no-bootloader", action="store_true")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "status": cmd_status,
        "check": cmd_check,
        "update": cmd_update,
        "initramfs": cmd_initramfs,
        "prune": cmd_prune,
    }
    return dispatch[args.command](args)

"""Typed data models and JSON envelope helpers for tansetsu_lib."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from . import SCHEMA_VERSION, VERSION


class KernelMode(str, Enum):
    DIST_BIN = "dist-bin"
    DIST_SRC = "dist-src"
    CUSTOM = "custom"


class BootloaderKind(str, Enum):
    GRUB2 = "grub2"
    SYSTEMD_BOOT = "systemd-boot"
    EFISTUB = "efistub"
    UNKNOWN = "unknown"


class InitramfsKind(str, Enum):
    INSTALLKERNEL_UKI = "installkernel-uki"
    INSTALLKERNEL_DRACUT = "installkernel-dracut"
    STANDALONE_DRACUT = "standalone-dracut"
    MONOLITHIC = "monolithic"


@dataclass
class MountInfo:
    path: str
    mounted: bool
    rw: bool
    fstype: str
    free_mib: int
    total_mib: int
    free_inodes: int | None = None
    separate: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BootloaderInfo:
    kind: BootloaderKind
    config_path: str | None = None
    esp_path: str | None = None
    shim_detected: bool = False
    entries_count: int = 0
    duplicate_grub_cfg: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind.value
        return d


@dataclass
class InitramfsBackendInfo:
    generator: str
    layout: str
    uki_enabled: bool
    kind: InitramfsKind
    plymouth: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = self.kind.value
        return d


@dataclass
class KernelInfo:
    kver: str
    mode: KernelMode
    dist_atom: str | None = None
    running: bool = False
    verified: bool = False
    pinned: bool = False
    image_path: str | None = None
    initramfs_path: str | None = None
    uki_path: str | None = None
    modules_dir: str | None = None
    source_dir: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["mode"] = self.mode.value
        return d


@dataclass
class CheckFinding:
    code: str
    severity: str  # "info" | "warn" | "fail"
    message: str
    remediation: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PreflightReport:
    ok: bool
    findings: list[CheckFinding] = field(default_factory=list)
    mounts: dict[str, MountInfo] = field(default_factory=dict)
    reboot_required: bool = False
    external_modules_rebuild_needed: list[str] = field(default_factory=list)

    def warnings(self) -> list[str]:
        return [f.message for f in self.findings if f.severity == "warn"]

    def errors(self) -> list[str]:
        return [f.message for f in self.findings if f.severity == "fail"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "reboot_required": self.reboot_required,
            "external_modules_rebuild_needed": self.external_modules_rebuild_needed,
            "mounts": {k: v.to_dict() for k, v in self.mounts.items()},
            "findings": [f.to_dict() for f in self.findings],
        }


@dataclass
class UpgradePlan:
    mode: KernelMode
    running_kernel: str
    target_kver: str | None
    source_dir: str | None
    config_fragments: list[str] = field(default_factory=list)
    rebuild_modules: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    update_bootloader: bool = True

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["mode"] = self.mode.value
        return d


@dataclass
class PrunePlan:
    keep: int
    running_kernel: str
    to_keep: list[str] = field(default_factory=list)
    to_remove: list[str] = field(default_factory=list)
    protected_reasons: dict[str, str] = field(default_factory=dict)
    update_bootloader: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StateRecord:
    verified_kernels: dict[str, str] = field(default_factory=dict)  # kver -> boot_id
    pending_kernels: list[str] = field(default_factory=list)
    pinned_kernels: list[str] = field(default_factory=list)
    saved_boot_order: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def make_envelope(
    command: str,
    ok: bool,
    exit_code: int,
    data: dict[str, Any],
    *,
    pretend: bool = False,
    warnings: list[str] | None = None,
    errors: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": "tansetsu",
        "version": VERSION,
        "command": command,
        "ok": ok,
        "exit_code": exit_code,
        "pretend": pretend,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data": data,
        "warnings": warnings or [],
        "errors": errors or [],
    }

"""tansetsu_lib — Atomic Zero-Brick kernel, initramfs/UKI, and bootloader manager for Kensan Linux."""

VERSION = "0.0.4"
SCHEMA_VERSION = "1.0"

from .models import (
    BootloaderInfo,
    BootloaderKind,
    CheckFinding,
    InitramfsBackendInfo,
    InitramfsKind,
    KernelInfo,
    KernelMode,
    MountInfo,
    PreflightReport,
    PrunePlan,
    StateRecord,
    UpgradePlan,
    make_envelope,
)

__all__ = [
    "BootloaderInfo",
    "BootloaderKind",
    "CheckFinding",
    "InitramfsBackendInfo",
    "InitramfsKind",
    "KernelInfo",
    "KernelMode",
    "MountInfo",
    "PreflightReport",
    "PrunePlan",
    "SCHEMA_VERSION",
    "StateRecord",
    "UpgradePlan",
    "VERSION",
    "make_envelope",
]

"""Atomic kernel verification state store (/var/lib/tansetsu/state.json)."""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
from pathlib import Path
from typing import Iterator

from .models import StateRecord

DEFAULT_STATE_PATH = Path("/var/lib/tansetsu/state.json")
DEFAULT_LOCK_PATH = Path("/run/tansetsu.lock")
BOOT_ID_PATH = Path("/proc/sys/kernel/random/boot_id")


def get_boot_id(boot_id_path: Path = BOOT_ID_PATH) -> str:
    try:
        return boot_id_path.read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


@contextlib.contextmanager
def state_lock(lock_path: Path = DEFAULT_LOCK_PATH) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def load_state(state_path: Path = DEFAULT_STATE_PATH) -> StateRecord:
    if not state_path.exists():
        return StateRecord()
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return StateRecord()
    return StateRecord(
        verified_kernels=dict(raw.get("verified_kernels", {})),
        pending_kernels=list(raw.get("pending_kernels", [])),
        pinned_kernels=list(raw.get("pinned_kernels", [])),
        saved_boot_order=raw.get("saved_boot_order"),
    )


def save_state(
    state: StateRecord,
    state_path: Path = DEFAULT_STATE_PATH,
    lock_path: Path = DEFAULT_LOCK_PATH,
) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state.to_dict(), indent=2, sort_keys=True) + "\n"
    with state_lock(lock_path):
        tmp_path = state_path.with_suffix(".json.tmp")
        fd = os.open(str(tmp_path), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o644)
        try:
            os.write(fd, payload.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp_path, state_path)


def mark_kernel_verified(
    kver: str,
    *,
    boot_id: str | None = None,
    state_path: Path = DEFAULT_STATE_PATH,
    lock_path: Path = DEFAULT_LOCK_PATH,
    persist: bool = True,
) -> StateRecord:
    state = load_state(state_path)
    bid = boot_id or get_boot_id()
    state.verified_kernels[kver] = bid
    if kver in state.pending_kernels:
        state.pending_kernels.remove(kver)
    if persist:
        try:
            save_state(state, state_path=state_path, lock_path=lock_path)
        except PermissionError:
            pass
    return state


def mark_kernel_pending(
    kver: str,
    *,
    state_path: Path = DEFAULT_STATE_PATH,
    lock_path: Path = DEFAULT_LOCK_PATH,
) -> StateRecord:
    state = load_state(state_path)
    if kver not in state.pending_kernels and kver not in state.verified_kernels:
        state.pending_kernels.append(kver)
    save_state(state, state_path=state_path, lock_path=lock_path)
    return state


def set_kernel_pin(
    kver: str,
    pinned: bool,
    *,
    state_path: Path = DEFAULT_STATE_PATH,
    lock_path: Path = DEFAULT_LOCK_PATH,
) -> StateRecord:
    state = load_state(state_path)
    if pinned and kver not in state.pinned_kernels:
        state.pinned_kernels.append(kver)
    elif not pinned and kver in state.pinned_kernels:
        state.pinned_kernels.remove(kver)
    save_state(state, state_path=state_path, lock_path=lock_path)
    return state

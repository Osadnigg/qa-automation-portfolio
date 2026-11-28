"""Force stop: terminate only the process tree this run started (pytest + its Chromium children)."""

from __future__ import annotations

from dataclasses import dataclass

import psutil


@dataclass(frozen=True)
class ProcessIdentity:
    pid: int
    create_time: float


def capture_identity(pid: int) -> ProcessIdentity | None:
    try:
        return ProcessIdentity(pid, psutil.Process(pid).create_time())
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return None


def terminate_owned_tree(identity: ProcessIdentity, timeout: float = 5.0) -> dict:
    """Terminate the root and all descendants; kill whatever survives the timeout."""
    try:
        root = psutil.Process(identity.pid)
        if abs(root.create_time() - identity.create_time) > 0.01:
            return {"ok": False, "reason": "pid reused by another process, nothing terminated"}
        procs = root.children(recursive=True) + [root]
    except psutil.NoSuchProcess:
        return {"ok": True, "reason": "already exited", "terminated": 0}
    for p in procs:
        try:
            p.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    _, alive = psutil.wait_procs(procs, timeout=timeout)
    for p in alive:
        try:
            p.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return {"ok": True, "terminated": len(procs), "killed": len(alive)}

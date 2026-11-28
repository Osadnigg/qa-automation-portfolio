"""Run folders under reports/gui-runs/<run_id>/: run.json (manifest), events.jsonl, console.log,
summary.json, report.html, artifacts/. Atomic JSON writes; corrupt runs are skipped, not fatal."""

from __future__ import annotations

import json
import os
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path

from qa_runner.commands import REPO_ROOT

RUNS_DIR = REPO_ROOT / "reports" / "gui-runs"


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4)


def create_run_dir(run_id: str, root: Path | None = None) -> Path:
    path = (root or RUNS_DIR) / run_id
    path.mkdir(parents=True, exist_ok=False)
    return path


def write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    os.replace(tmp, path)


def read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def list_runs(root: Path | None = None) -> list[dict]:
    """Newest first. Each entry: manifest fields + summary (or None if incomplete)."""
    root = root or RUNS_DIR
    if not root.exists():
        return []
    runs = []
    for d in sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True):
        manifest = read_json(d / "run.json")
        if manifest is None:
            continue
        summary = read_json(d / "summary.json")
        runs.append({**manifest, "dir": str(d), "summary": summary})
    return runs


def delete_run(run_id: str, root: Path | None = None) -> None:
    root = root or RUNS_DIR
    target = (root / run_id).resolve()
    if target.parent != root.resolve() or not target.is_dir():
        raise ValueError(f"refusing to delete {target}")
    shutil.rmtree(target)


def runs_size_bytes(root: Path | None = None) -> int:
    root = root or RUNS_DIR
    if not root.exists():
        return 0
    return sum(f.stat().st_size for f in root.rglob("*") if f.is_file())

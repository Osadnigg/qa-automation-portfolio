"""Safe artifact lookup. Paths are always resolved inside the run directory."""

from __future__ import annotations

from pathlib import Path


def is_inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def resolve_run_relative(run_dir: str | Path, rel: str) -> Path | None:
    """Turn a run-relative path into an absolute one, refusing anything outside run_dir."""
    run_dir = Path(run_dir)
    candidate = (run_dir / rel).resolve()
    return candidate if is_inside(candidate, run_dir) and candidate.exists() else None


def find_artifacts(run_dir: str | Path, output_path: str | None) -> list[dict]:
    """List screenshots and traces Playwright saved for one test (its output_path folder)."""
    if not output_path:
        return []
    run_dir = Path(run_dir).resolve()
    folder = Path(output_path).resolve()
    if not folder.is_dir() or not is_inside(folder, run_dir):
        return []
    found = []
    for f in sorted(folder.rglob("*")):
        if not f.is_file():
            continue
        if f.suffix.lower() == ".png":
            kind = "screenshot"
        elif f.suffix.lower() == ".zip":
            kind = "trace"
        elif f.suffix.lower() in (".webm", ".mp4"):
            kind = "video"
        else:
            continue
        found.append({"kind": kind, "path": f.relative_to(run_dir).as_posix()})
    return found

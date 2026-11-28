"""Builds argv and environment for discovery and run processes. No shell, no string joining."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]  # folder that contains qa_runner/
REPO_ROOT = PACKAGE_ROOT  # project whose tests are run; overridable in runner tests
TEST_ROOT = "tests"
PRESETS = {"all": None, "smoke": "smoke", "ui": "ui", "api": "api"}

# Reset the repo addopts (CLI html/allure output) so GUI runs write only into their own run folder.
_BASE = ["-u", "-m", "pytest", "-p", "qa_runner.pytest_plugin", "-o", "addopts=", "-p", "no:cacheprovider", "--color=no"]


@dataclass(frozen=True)
class RunRequest:
    preset: str = "all"  # all | smoke | ui | api | custom | rerun
    nodeids: tuple[str, ...] = ()  # used for custom / rerun
    headed: bool = False
    parent_run_id: str | None = None
    label: str = ""

    @property
    def title(self) -> str:
        return self.label or {"all": "All tests", "smoke": "Smoke", "ui": "UI", "api": "API"}.get(self.preset, "Custom selection")


@dataclass
class Command:
    program: str
    args: list[str]
    cwd: str
    env: dict[str, str] = field(default_factory=dict)

    def display(self) -> str:
        return " ".join([Path(self.program).name, *self.args])


def build_env() -> dict[str, str]:
    env = dict(os.environ)
    env.pop("PYTEST_ADDOPTS", None)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(PACKAGE_ROOT), env.get("PYTHONPATH")]))
    return env


def _qa_opts(run_id: str, events: Path, stop_file: Path | None) -> list[str]:
    opts = [f"--qa-run-id={run_id}", f"--qa-events={events}"]
    if stop_file is not None:
        opts.append(f"--qa-stop-file={stop_file}")
    return opts


def build_discovery_command(run_id: str, events: Path) -> Command:
    args = [*_BASE, TEST_ROOT, "--collect-only", "-q", *_qa_opts(run_id, events, None)]
    return Command(sys.executable, args, str(REPO_ROOT), build_env())


def validate_request(request: RunRequest) -> str | None:
    if request.preset in ("custom", "rerun") and not request.nodeids:
        return "No tests selected"
    if request.preset not in PRESETS and request.preset not in ("custom", "rerun"):
        return f"Unknown preset {request.preset!r}"
    return None


def build_run_command(request: RunRequest, run_id: str, run_dir: Path) -> Command:
    problem = validate_request(request)
    if problem:
        raise ValueError(problem)
    if request.preset in ("custom", "rerun"):
        selection = list(request.nodeids)
    else:
        selection = [TEST_ROOT]
        marker = PRESETS[request.preset]
        if marker:
            selection += ["-m", marker]
    args = [
        *_BASE,
        *selection,
        *_qa_opts(run_id, run_dir / "events.jsonl", run_dir / "stop.request"),
        "--browser", "chromium",
        "--screenshot", "only-on-failure",
        "--tracing", "retain-on-failure",
        "--output", str(run_dir / "artifacts"),
        f"--html={run_dir / 'report.html'}",
        "--self-contained-html",
        "-v", "--tb=short",
    ]
    if request.headed:
        args.append("--headed")
    return Command(sys.executable, args, str(REPO_ROOT), build_env())

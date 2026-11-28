"""Single source of truth for one run: collection + per-test results, built only from protocol events.
Pure Python, no Qt, so it is unit-testable and reused for history."""

from __future__ import annotations

from dataclasses import dataclass, field

from qa_runner import aggregation as agg


@dataclass
class TestCase:
    nodeid: str
    path: str = ""
    name: str = ""
    line: int | None = None
    markers: list[str] = field(default_factory=list)

    @property
    def kind(self) -> str:
        if "ui" in self.markers:
            return "UI"
        if "api" in self.markers:
            return "API"
        return "-"


@dataclass
class TestResult:
    status: str = agg.QUEUED
    duration_s: float | None = None
    phases: list[dict] = field(default_factory=list)  # test_phase payloads in arrival order
    artifacts: list[dict] = field(default_factory=list)

    @property
    def error_text(self) -> str:
        return "\n\n".join(
            f"[{p['phase']}] {p['longrepr']}" for p in self.phases if p.get("outcome") == "failed" and p.get("longrepr")
        )


@dataclass
class RunState:
    run_id: str
    cases: dict[str, TestCase] = field(default_factory=dict)  # collection order
    results: dict[str, TestResult] = field(default_factory=dict)
    collected: int = 0
    deselected: int = 0
    collection_errors: list[dict] = field(default_factory=list)
    current: str | None = None
    session_finished: dict | None = None
    stop_acknowledged: bool = False
    internal_errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def apply(self, event: dict) -> str:
        """Apply one validated event; returns its type."""
        t, d = event["type"], event["data"]
        if t == "collection_finished":
            self.collected = d["total"]
            self.deselected = d.get("deselected", 0)
            self.cases = {i["nodeid"]: TestCase(**{k: i.get(k) for k in ("nodeid", "path", "name", "line")}, markers=i.get("markers", [])) for i in d["items"]}
            self.results = {nid: TestResult() for nid in self.cases}
        elif t == "collection_error":
            self.collection_errors.append(d)
        elif t == "test_started":
            self.current = d["nodeid"]
            self._result(d["nodeid"]).status = agg.RUNNING
        elif t == "test_phase":
            self._result(d["nodeid"]).phases.append(d)
        elif t == "test_finished":
            r = self._result(d["nodeid"])
            r.status = d["status"]
            r.duration_s = d.get("duration_s")
            r.artifacts = d.get("artifacts", [])
            if self.current == d["nodeid"]:
                self.current = None
        elif t == "stop_acknowledged":
            self.stop_acknowledged = True
        elif t == "internal_error":
            self.internal_errors.append(d.get("message", ""))
        elif t == "session_finished":
            self.session_finished = d
        return t

    def _result(self, nodeid: str) -> TestResult:
        if nodeid not in self.results:
            self.warnings.append(f"event for test outside collection: {nodeid}")
            self.cases.setdefault(nodeid, TestCase(nodeid=nodeid, name=nodeid.split("::")[-1]))
            self.results[nodeid] = TestResult()
        return self.results[nodeid]

    # ---------- derived ----------

    @property
    def completed(self) -> int:
        return sum(1 for r in self.results.values() if r.status in agg.FINAL_STATUSES)

    def counts(self) -> dict[str, int]:
        return agg.derive_counts([r.status for r in self.results.values()], self.collected)

    def failed_nodeids(self) -> list[str]:
        return [nid for nid, r in self.results.items() if r.status in (agg.FAILED, agg.ERROR)]

    def mark_unfinished(self) -> None:
        """After the process ends: running -> interrupted, queued -> not_run."""
        for r in self.results.values():
            if r.status == agg.RUNNING:
                r.status = agg.INTERRUPTED
            elif r.status == agg.QUEUED:
                r.status = agg.NOT_RUN

    # ---------- persistence ----------

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "collected": self.collected,
            "deselected": self.deselected,
            "collection_errors": self.collection_errors,
            "stop_acknowledged": self.stop_acknowledged,
            "internal_errors": self.internal_errors,
            "warnings": self.warnings,
            "cases": [c.__dict__ for c in self.cases.values()],
            "results": {nid: r.__dict__ for nid, r in self.results.items()},
        }

    @classmethod
    def from_dict(cls, d: dict) -> "RunState":
        s = cls(run_id=d["run_id"])
        s.collected = d.get("collected", 0)
        s.deselected = d.get("deselected", 0)
        s.collection_errors = d.get("collection_errors", [])
        s.stop_acknowledged = d.get("stop_acknowledged", False)
        s.internal_errors = d.get("internal_errors", [])
        s.warnings = d.get("warnings", [])
        s.cases = {c["nodeid"]: TestCase(**c) for c in d.get("cases", [])}
        s.results = {nid: TestResult(**r) for nid, r in d.get("results", {}).items()}
        return s

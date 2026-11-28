"""Pure result reduction. pytest sends up to three reports per test (setup/call/teardown);
a test gets exactly one final status."""

from __future__ import annotations

PASSED, FAILED, ERROR, SKIPPED, XFAILED, XPASSED = "passed", "failed", "error", "skipped", "xfailed", "xpassed"
NOT_RUN, QUEUED, RUNNING, INTERRUPTED = "not_run", "queued", "running", "interrupted"
FINAL_STATUSES = (PASSED, FAILED, ERROR, SKIPPED, XFAILED, XPASSED)

# Run terminal states
RUN_PASSED, RUN_FAILED, RUN_CANCELLED, RUN_EMPTY, RUN_INFRA_ERROR = "PASSED", "FAILED", "CANCELLED", "EMPTY", "INFRA_ERROR"


def reduce_phases(phases: dict[str, dict]) -> str:
    """phases: {"setup"|"call"|"teardown": {"outcome": str, "wasxfail": str|None}}."""
    setup, call, teardown = phases.get("setup"), phases.get("call"), phases.get("teardown")

    def failed(p):
        return p is not None and p.get("outcome") == "failed"

    if failed(setup) or failed(teardown):
        return ERROR
    if failed(call):
        return FAILED
    for p in (setup, call):
        if p is not None and p.get("outcome") == "skipped" and p.get("wasxfail") is not None:
            return XFAILED
    if call is not None and call.get("outcome") == "passed" and call.get("wasxfail") is not None:
        return XPASSED
    if any(p is not None and p.get("outcome") == "skipped" for p in (setup, call, teardown)):
        return SKIPPED
    if call is not None and call.get("outcome") == "passed":
        return PASSED
    return NOT_RUN


def derive_counts(statuses: list[str], total: int) -> dict[str, int]:
    counts = {k: 0 for k in FINAL_STATUSES}
    for s in statuses:
        if s in counts:
            counts[s] += 1
    completed = sum(counts.values())
    counts["not_run"] = max(total - completed, 0)
    return counts


def headline(counts: dict[str, int]) -> dict[str, int]:
    """UI headline numbers: Failed = failed + error, Skipped = skipped + xfailed."""
    return {
        "passed": counts.get(PASSED, 0),
        "failed": counts.get(FAILED, 0) + counts.get(ERROR, 0),
        "skipped": counts.get(SKIPPED, 0) + counts.get(XFAILED, 0),
        "xpassed": counts.get(XPASSED, 0),
    }


def classify_run(
    exit_code: int | None,
    *,
    crashed: bool,
    session_finished: bool,
    stop_acknowledged: bool,
    collection_errors: int,
    counts: dict[str, int],
    force_stopped: bool = False,
) -> tuple[str, str]:
    """Return (terminal_state, human reason)."""
    if force_stopped:
        return RUN_CANCELLED, "Force stopped by user"
    if crashed or exit_code is None:
        return RUN_INFRA_ERROR, "pytest process crashed or failed to start"
    failures = counts.get(FAILED, 0) + counts.get(ERROR, 0)
    if exit_code == 2 and stop_acknowledged:
        return RUN_CANCELLED, "Stopped by user"
    if collection_errors:
        return RUN_INFRA_ERROR, f"Collection failed ({collection_errors} error(s))"
    if exit_code == 5:
        return RUN_EMPTY, "No tests collected"
    if not session_finished:
        return RUN_INFRA_ERROR, "Run ended without a complete event stream"
    if exit_code == 0 and failures == 0 and counts.get("not_run", 0) == 0:
        return RUN_PASSED, "All selected tests completed"
    if exit_code == 1 and failures > 0:
        return RUN_FAILED, f"{failures} test(s) failed"
    if exit_code == 0 and stop_acknowledged:
        return RUN_CANCELLED, "Stopped by user"
    return RUN_INFRA_ERROR, f"Unexpected pytest exit code {exit_code}"

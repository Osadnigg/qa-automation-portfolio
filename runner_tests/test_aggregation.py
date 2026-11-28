import pytest

from qa_runner import aggregation as agg


def ph(outcome, wasxfail=None):
    return {"outcome": outcome, "wasxfail": wasxfail}


@pytest.mark.parametrize(
    "phases, expected",
    [
        ({"setup": ph("passed"), "call": ph("passed"), "teardown": ph("passed")}, agg.PASSED),
        ({"setup": ph("passed"), "call": ph("failed"), "teardown": ph("passed")}, agg.FAILED),
        ({"setup": ph("failed"), "teardown": ph("passed")}, agg.ERROR),
        ({"setup": ph("passed"), "call": ph("failed"), "teardown": ph("failed")}, agg.ERROR),
        ({"setup": ph("skipped"), "teardown": ph("passed")}, agg.SKIPPED),
        ({"setup": ph("passed"), "call": ph("skipped", "bug"), "teardown": ph("passed")}, agg.XFAILED),
        ({"setup": ph("passed"), "call": ph("passed", "bug"), "teardown": ph("passed")}, agg.XPASSED),
        ({"setup": ph("passed")}, agg.NOT_RUN),
        ({}, agg.NOT_RUN),
    ],
    ids=["pass", "fail", "setup_error", "teardown_error_wins", "skip", "xfail", "xpass", "no_call", "nothing"],
)
def test_reduce_phases(phases, expected):
    assert agg.reduce_phases(phases) == expected


def test_three_phase_reports_count_as_one_test():
    statuses = [agg.reduce_phases({"setup": ph("passed"), "call": ph("passed"), "teardown": ph("passed")})] * 28
    counts = agg.derive_counts(statuses, 28)
    assert counts["passed"] == 28 and counts["not_run"] == 0


def test_headline_merges_error_and_xfail():
    h = agg.headline({"passed": 3, "failed": 1, "error": 2, "skipped": 1, "xfailed": 1, "xpassed": 1})
    assert h == {"passed": 3, "failed": 3, "skipped": 2, "xpassed": 1}


@pytest.mark.parametrize(
    "exit_code, kwargs, expected",
    [
        (0, {}, agg.RUN_PASSED),
        (1, {"counts": {"failed": 1, "not_run": 0}}, agg.RUN_FAILED),
        (2, {"stop_acknowledged": True}, agg.RUN_CANCELLED),
        (2, {"collection_errors": 1}, agg.RUN_INFRA_ERROR),
        (5, {}, agg.RUN_EMPTY),
        (0, {"session_finished": False}, agg.RUN_INFRA_ERROR),
        (None, {}, agg.RUN_INFRA_ERROR),
        (3, {}, agg.RUN_INFRA_ERROR),
        (1, {"counts": {"failed": 0, "not_run": 0}}, agg.RUN_INFRA_ERROR),
    ],
    ids=["passed", "failed", "cancelled", "collection_error", "empty", "no_session_end", "crash", "internal", "exit1_no_failures"],
)
def test_classify_run(exit_code, kwargs, expected):
    base = {"crashed": False, "session_finished": True, "stop_acknowledged": False, "collection_errors": 0, "counts": {"not_run": 0}}
    base.update(kwargs)
    assert agg.classify_run(exit_code, **base)[0] == expected

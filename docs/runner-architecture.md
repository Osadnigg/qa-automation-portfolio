# QA Test Runner: architecture

Desktop shell over the existing pytest suite. The tests stay plain pytest: CI and the command line do not need the GUI.

## Components

```
PySide6 GUI (main thread)
  MainWindow -> RunnerPage / HistoryPage -> RunController
                                   | QProcess (no shell, argv list)
                                   v
        python -u -m pytest ... -p qa_runner.pytest_plugin --qa-events=<run>/events.jsonl
                                   | appends one JSON event per line
                                   v
        reports/gui-runs/<run_id>/  run.json  events.jsonl  console.log  summary.json  report.html  artifacts/
```

| Module | Responsibility | Qt? |
|---|---|---|
| `pytest_plugin.py` | pytest hooks -> events; no-op unless `--qa-events` is passed | no |
| `protocol.py` | event envelope v1, emitter, incremental reader with validation | no |
| `aggregation.py` | one status per test from setup/call/teardown; run classification | no |
| `run_state.py` | collection + results built only from events; serializable for history | no |
| `commands.py` | argv / env for discovery and runs | no |
| `history.py`, `artifacts.py` | run folders, atomic JSON, safe artifact paths | no |
| `process_tree.py` | force stop: terminate only this run's pytest + Chromium tree (psutil) | no |
| `controller.py` | QProcess, polling, stop, finalization, signals | yes |
| `ui/*` | widgets; they only call the controller | yes |

## Event protocol v1

Every line: `{"v":1,"run_id":"...","seq":N,"ts":"UTC ISO","type":"...","data":{...}}`.

Types: `session_started`, `collection_finished` (items with nodeid, path, line, markers), `collection_error`, `test_started`, `test_phase` (setup/call/teardown: outcome, duration, traceback, captured sections), `test_finished` (final status, duration, artifacts), `stop_acknowledged`, `internal_error`, `interrupted`, `session_finished` (exit code, counts).

The reader keeps a byte offset, waits for complete lines, rejects other run ids, duplicate or unknown records, and reports gaps as warnings. A malformed stream never turns into "passed".

## Result rules

- setup or teardown failed -> **error**; call failed -> **failed**; skipped with `wasxfail` -> **xfailed**; passed with `wasxfail` -> **xpassed**; skipped -> **skipped**; call passed -> **passed**.
- One test = one result, even though pytest sends three reports.
- Headline: Failed = failed + error, Skipped = skipped + xfailed.
- Run state: exit 0 + complete stream -> PASSED; exit 1 with failures -> FAILED; exit 2 after an acknowledged stop -> CANCELLED; exit 5 -> EMPTY; anything else (crash, collection error, missing `session_finished`) -> INFRA_ERROR.

## Stop

1. **Stop** writes `stop.request`. The plugin checks it after each test and sets `session.shouldstop`, so the current test and its fixtures finish cleanly.
2. **Force stop…** (after confirmation) terminates the pytest process tree with psutil, after checking the process create time so a reused PID is never touched.

## Artifacts

Runs use `--screenshot only-on-failure --tracing retain-on-failure --output <run>/artifacts`. The plugin maps each test to its `output_path` fixture folder, so a screenshot or trace is attached to exactly that test. Traces open in the Playwright Trace Viewer. pytest-playwright 0.6.2 failed to save screenshots with current Playwright ("unsupported mime type"), so the project pins 0.9.0.

## Tests of the runner

`runner_tests/` (40 tests) run on a temporary sample project, offscreen, with no network:

```bash
pytest runner_tests -o addopts=
```

They cover phase reduction, run classification, protocol validation, the plugin on pass/fail/skip/xfail/setup error/parametrized tests, collection metadata, stop before the first test and after the current test, rerun of failed tests, history and safe artifact paths, and a GUI smoke test of the real window.

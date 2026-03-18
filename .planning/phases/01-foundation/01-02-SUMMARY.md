---
phase: 01-foundation
plan: 02
subsystem: testing
tags: [pytest, ultralytics, yolo, benchmark, numpy, torch]

# Dependency graph
requires:
  - phase: 01-01
    provides: Python 3.11 venv with ultralytics 8.4.23, pytest, ruff, black installed
provides:
  - pytest smoke tests confirming YOLO11n loads and runs inference (tests/conftest.py, tests/test_smoke.py)
  - Session-scoped model fixture with local/download fallback in conftest.py
  - Multi-resolution FPS benchmark script at 320/416/640 with warm-up and JSON output
affects: [01-03-foundation, 03-detection, 04-counting]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Session-scoped pytest fixture with os.path.exists fallback for local vs auto-download model
    - Wall-clock benchmark with warm-up: 5 warmup runs excluded from N=30 timed measurements
    - benchmark_results.json includes system info, per-resolution results, and onnx_needed flag

key-files:
  created:
    - tests/conftest.py
    - tests/test_smoke.py
    - scripts/benchmark.py
  modified: []

key-decisions:
  - "Session-scoped fixture avoids re-loading model for each test (load once, reuse across session)"
  - "benchmark.py writes benchmark_results.json to project root for downstream phase decision-making"
  - "15 FPS target threshold in benchmark.py — flags ONNX export path if no resolution meets it"

patterns-established:
  - "Model fixture pattern: try models/yolo11n.pt first (offline), fall back to yolo11n.pt (auto-download)"
  - "Benchmark warm-up: always run N_WARMUP=5 calls before timing to exclude JIT trace overhead"

requirements-completed: []

# Metrics
duration: 4min
completed: 2026-03-18
---

# Phase 1 Plan 02: Smoke Tests and FPS Benchmark Summary

**pytest fixture with YOLO11n local/download fallback, two smoke tests passing, and wall-clock FPS benchmark script saving benchmark_results.json with ONNX flag**

## Performance

- **Duration:** 4 min
- **Started:** 2026-03-18T20:18:06Z
- **Completed:** 2026-03-18T20:22:00Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- Created session-scoped pytest fixture in conftest.py that tries local model path first, falls back to Ultralytics auto-download
- Both smoke tests (test_model_loads, test_inference_runs) pass in 0.07s against the installed yolo11n.pt
- Benchmark script measures wall-clock FPS at 320/416/640 with configurable warm-up (default 5) and timed runs (default 30), saves structured JSON output

## Task Commits

Each task was committed atomically:

1. **Task 1: Write pytest smoke tests with model fixture** - `1dbe378` (feat)
2. **Task 2: Write multi-resolution FPS benchmark script** - `e13d54a` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified

- `tests/conftest.py` - Session-scoped YOLO model fixture with local/download fallback
- `tests/test_smoke.py` - test_model_loads and test_inference_runs smoke tests
- `scripts/benchmark.py` - FPS benchmark at 320/416/640, saves benchmark_results.json

## Decisions Made

- Session-scoped fixture: model is loaded once per test session, shared across all tests — avoids repeated 0.85s load overhead
- benchmark.py writes to project root (not scripts/) so benchmark_results.json is easily accessible at top level
- 15 FPS target threshold hardcoded in benchmark.py — matches the project requirement from RESEARCH.md; if no resolution meets it, onnx_needed=True is set in JSON output for Phase 3 decision

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed unsorted import blocks (ruff I001) in test files**
- **Found during:** Task 1 (Write pytest smoke tests with model fixture)
- **Issue:** conftest.py had stdlib import (os) not separated from third-party imports (pytest, ultralytics) by blank line; ruff I001 flagged unsorted import block
- **Fix:** Added blank line between stdlib and third-party imports; removed unused pytest and ultralytics.YOLO imports from test_smoke.py (F401); ran black to normalize whitespace
- **Files modified:** tests/conftest.py, tests/test_smoke.py
- **Verification:** ruff and black both pass with exit 0; tests still pass 2/2
- **Committed in:** 1dbe378 (Task 1 commit)

**2. [Rule 1 - Bug] Fixed unsorted import block (ruff I001) in benchmark script**
- **Found during:** Task 2 (Write multi-resolution FPS benchmark script)
- **Issue:** scripts/benchmark.py had stdlib block not separated from third-party block
- **Fix:** Ran ruff --fix then black to normalize
- **Files modified:** scripts/benchmark.py
- **Verification:** ruff and black both pass; --help prints usage correctly
- **Committed in:** e13d54a (Task 2 commit)

---

**Total deviations:** 2 auto-fixed (2 Rule 1 - import formatting)
**Impact on plan:** Linting auto-fixes only, no logic changes. No scope creep.

## Issues Encountered

None beyond the import formatting issues documented above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- `python -m pytest tests/ -v` passes with 2 tests in 0.07s — Phase 1 pytest success criterion met
- benchmark.py ready to run: `python scripts/benchmark.py` will load yolo11n.pt and produce FPS data
- benchmark_results.json (once run) will determine whether Phase 3 uses PyTorch directly or needs ONNX export
- Plan 01-03 (benchmark execution on target hardware) can proceed immediately

## Self-Check: PASSED

- tests/conftest.py: FOUND
- tests/test_smoke.py: FOUND
- scripts/benchmark.py: FOUND
- .planning/phases/01-foundation/01-02-SUMMARY.md: FOUND
- Commit 1dbe378 (Task 1): FOUND in git log
- Commit e13d54a (Task 2): FOUND in git log

---
*Phase: 01-foundation*
*Completed: 2026-03-18*

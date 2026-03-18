---
phase: 01-foundation
plan: "03"
subsystem: infra
tags: [yolo11n, benchmark, fps, cpu-inference, onnx]

# Dependency graph
requires:
  - phase: 01-02
    provides: benchmark.py script and benchmark infrastructure
provides:
  - benchmark_results.json with measured FPS at 320, 416, 640px on target hardware
  - Confirmed resolution decision (imgsz=640, 26.6 FPS) in STATE.md
  - CPU throughput risk closed — no ONNX export needed
affects: [02-data, 03-pipeline, config.yaml imgsz setting]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Resolution selection: use highest resolution that meets 15 FPS target"
    - "onnx_needed flag in benchmark_results.json drives Phase 3 export decisions"

key-files:
  created: []
  modified:
    - benchmark_results.json
    - .planning/STATE.md

key-decisions:
  - "imgsz=640 selected as production resolution: 26.6 FPS on Apple arm (12 cores), well above 15 FPS target"
  - "ONNX export not needed: all three resolutions (320/416/640) meet the 15 FPS threshold on PyTorch CPU"

patterns-established:
  - "Benchmark gate: measure on real hardware before writing pipeline code, not estimates"

requirements-completed: []

# Metrics
duration: 5min
completed: 2026-03-18
---

# Phase 1 Plan 03: FPS Benchmark Summary

**YOLO11n CPU inference benchmarked at 320/416/640px on Apple arm (12 cores): 640px achieves 26.6 FPS, confirming imgsz=640 with no ONNX export required**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-03-18
- **Completed:** 2026-03-18
- **Tasks:** 3 (including human checkpoint)
- **Files modified:** 2

## Accomplishments

- Ran 30-frame timed benchmark (+ 5 warm-up) at 320, 416, and 640px resolutions
- benchmark_results.json saved with full system info, per-resolution FPS, and recommendation
- STATE.md updated: benchmark decision recorded, Phase 1 CPU throughput blocker marked resolved
- User reviewed and approved benchmark results and resolution decision

## Task Commits

Each task was committed atomically:

1. **Task 1: Run benchmark and save results** - `d62599e` (feat)
2. **Task 2: Record resolution decision in STATE.md** - `f7bb8bc` (feat)
3. **Task 3: Review benchmark results and confirm resolution decision** - checkpoint (human-approved, no code commit)

**Plan metadata:** (docs commit — this summary)

## Files Created/Modified

- `benchmark_results.json` - FPS measurements at 320px (72.93), 416px (48.40), 640px (26.60) with recommendation and onnx_needed flag
- `.planning/STATE.md` - Decisions section updated with benchmark results; Phase 1 blocker marked resolved

## Decisions Made

- **imgsz=640 selected:** 26.6 FPS is 77% above the 15 FPS target, providing headroom for tracking overhead. Using the highest resolution that meets the target maximises detection accuracy.
- **ONNX not needed:** All three resolutions exceed 15 FPS on PyTorch CPU alone. The onnx_needed=false flag is recorded in benchmark_results.json for Phase 3 planning.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- CPU throughput risk is fully closed; application code can proceed
- config.yaml `inference.imgsz` should be set to 640 before Phase 3 pipeline work
- Phase 2 (data) concerns remain open: overhead pedestrian dataset availability and fine-tuning dataset angle coverage

---
*Phase: 01-foundation*
*Completed: 2026-03-18*

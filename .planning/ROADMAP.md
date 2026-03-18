# Roadmap: PeopleCounter

## Overview

Build a CPU-only people counting system in five phases that follow the strict dependency chain imposed by the architecture: foundation first, then model, then pipeline, then counting logic, then the application layer. Accuracy is validated before any API or dashboard is built — the pipeline must be trustworthy before it is exposed.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation** - Project scaffolding, dependencies pinned, YOLO11n baseline inference confirmed on target hardware with FPS benchmark (completed 2026-03-18)
- [ ] **Phase 2: Data and Model** - Public pedestrian dataset prepared and fine-tuned YOLO11n model validated for overhead detection
- [ ] **Phase 3: Detection and Tracking Pipeline** - Live video capture, person detection, ByteTrack ID assignment, and visualization running end-to-end
- [ ] **Phase 4: Counting Logic and Accuracy** - Counting line crossing with direction, track lifecycle management, and accuracy validated against ground truth
- [ ] **Phase 5: API, Persistence, and Dashboard** - SQLite event persistence, REST API, and Streamlit dashboard delivering live monitoring

## Phase Details

### Phase 1: Foundation
**Goal**: Project environment is ready and CPU throughput risk is resolved before any pipeline code is written
**Depends on**: Nothing (first phase)
**Requirements**: (no product requirements — prerequisite infrastructure)
**Success Criteria** (what must be TRUE):
  1. Running `python -m pytest` from project root passes with at least one smoke test
  2. YOLO11n loads and runs inference on a test image without errors
  3. FPS benchmark result on target hardware is recorded and a decision on inference resolution (320/416/640) and ONNX export need is documented
**Plans**: 3 plans

Plans:
- [ ] 01-01-PLAN.md — Project scaffold: structure, dependencies (CPU torch), config, Dockerfile, src stubs
- [ ] 01-02-PLAN.md — Smoke tests and FPS benchmark script (tests/conftest.py, tests/test_smoke.py, scripts/benchmark.py)
- [ ] 01-03-PLAN.md — Run benchmark on target hardware, record resolution decision in STATE.md

### Phase 2: Data and Model
**Goal**: Fine-tuned YOLO11n model reliably detects overhead pedestrians before any tracking or counting logic is built
**Depends on**: Phase 1
**Requirements**: DATA-01, DATA-02
**Success Criteria** (what must be TRUE):
  1. Dataset download, conversion, and train/val/test split runs end-to-end via a single script
  2. Fine-tuned model mAP on the held-out validation set is recorded and meets the agreed threshold
  3. Running inference on a sample frame from the deployment camera angle produces correct person detections (visible in output image)
**Plans**: TBD

### Phase 3: Detection and Tracking Pipeline
**Goal**: Real-time video stream is processed frame-by-frame with persistent track IDs visible and FPS confirmed acceptable
**Depends on**: Phase 2
**Requirements**: DET-01, DET-02, DET-03
**Success Criteria** (what must be TRUE):
  1. Running the pipeline on a recorded test video produces a file with bounding boxes and track IDs rendered on each frame
  2. Processing FPS on target CPU hardware meets or exceeds the minimum viable threshold documented in Phase 1
  3. Track IDs remain stable across frames for a person walking through the frame (no immediate ID churn on a clean test video)
**Plans**: TBD

### Phase 4: Counting Logic and Accuracy
**Goal**: The counter correctly classifies each person as entry or exit and accuracy is validated against ground truth before the API is built
**Depends on**: Phase 3
**Requirements**: DET-04, MON-01, MON-02
**Success Criteria** (what must be TRUE):
  1. Walking through the counting line in the entry direction increments the entry counter; exit direction increments the exit counter
  2. A person who pauses at the line and backs away is not counted (crossing zone prevents false triggers)
  3. Visualization output renders bounding boxes, track IDs, counting line, and running counter overlay on the video
  4. Accuracy evaluation script reports entry/exit error rate vs. manual ground truth, meeting the target threshold
**Plans**: TBD

### Phase 5: API, Persistence, and Dashboard
**Goal**: Operators can monitor live counts, view historical data, and verify service health via a web dashboard and REST API
**Depends on**: Phase 4
**Requirements**: API-01, API-02, API-03, API-04, MON-03
**Success Criteria** (what must be TRUE):
  1. `GET /stats` returns current entered, exited, and occupancy counts; `GET /health` returns service status
  2. Restarting the service preserves the entry/exit counts (counter state survives process restart via SQLite)
  3. Web dashboard shows live entry/exit/occupancy counters that update without a full page reload
  4. Dashboard displays historical charts of entries and exits aggregated by hour and day
**Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation | 3/3 | Complete    | 2026-03-18 |
| 2. Data and Model | 0/TBD | Not started | - |
| 3. Detection and Tracking Pipeline | 0/TBD | Not started | - |
| 4. Counting Logic and Accuracy | 0/TBD | Not started | - |
| 5. API, Persistence, and Dashboard | 0/TBD | Not started | - |

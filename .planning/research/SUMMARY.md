# Project Research Summary

**Project:** PeopleCounter
**Domain:** Real-time video-based people counting (camera feed → detection → tracking → counting → API/dashboard)
**Researched:** 2026-03-18
**Confidence:** MEDIUM

## Executive Summary

PeopleCounter is a single-camera, CPU-only people counting system that uses a computer vision pipeline to detect, track, and count persons crossing a virtual line at an entry/exit point. The recommended approach centers on a tight, well-established stack: YOLO11n (via Ultralytics) for detection, ByteTrack (bundled with Ultralytics) for IoU-based tracking, OpenCV for video I/O, FastAPI for the REST API, SQLite for event persistence, and Streamlit for the monitoring dashboard. This stack keeps the system within a single Python process, avoids GPU dependencies, and draws on mature libraries with predictable APIs. The entire pipeline runs in a single process with a multi-thread split: the video processing loop on the main thread, the API server on a daemon thread, sharing state through a thread-safe counter.

The most important architectural constraint is that accuracy drives everything. The dependency chain — detection quality → tracking → counting line crossing → occupancy — means a weak model or misconfigured tracker silently corrupts the counter. Research strongly recommends benchmarking the full pipeline on target hardware before building any application layer, and validating detection quality with the actual deployment camera before committing to a fine-tuning dataset. The MVP should be built in pipeline order: get the counter accurate first, then expose it via API, then add the dashboard.

The top risks are CPU throughput falling short of real-time at 640x640 input (mitigated by ONNX export, frame skipping, or resolution reduction), tracker ID switching causing double-counts (mitigated by crossing cooldowns, minimum track length gates, and tuned `max_age`/`min_hits`), and fine-tuning data not matching the deployment camera angle (mitigated by auditing dataset angle distribution and including actual deployment-camera frames in validation). These three risks can all cause undetected, systematic errors — they must be addressed before any production use.

---

## Key Findings

### Recommended Stack

The stack is unified around the Ultralytics library, which bundles detection (YOLO11n), tracking (ByteTrack), and counting line utilities (`solutions.ObjectCounter`) in a single dependency. This eliminates integration overhead and reduces the surface area for version mismatches. Where the `ObjectCounter` API has changed between minor versions, a fallback of ~30 lines of Python centroid-crossing logic is sufficient.

See [STACK.md](.planning/research/STACK.md) for full alternatives analysis and dependency list.

**Core technologies:**
- **YOLO11n (ultralytics 8.3+):** Person detection — fastest CPU-viable model with COCO person class pretrained; direct drop-in from YOLOv8n with ~10% speed gain.
- **ByteTrack (bundled):** Frame-to-frame ID assignment — IoU-only, no ReID embedding, CPU-safe; avoids doubling inference cost of DeepSORT.
- **OpenCV 4.9+:** Video capture and frame drawing — unambiguous standard for live stream and visualization.
- **FastAPI + uvicorn:** REST API — async-native, auto-docs, correct choice for ML Python services; Flask has no async.
- **SQLite (stdlib):** Event persistence — zero ops overhead, sufficient for <100 events/hour; PostgreSQL would be overengineering.
- **Streamlit 1.35+:** Monitoring dashboard — single-file, Python-native, delivers 90% of value at 10% of React effort for internal tooling.
- **PyTorch 2.3+ / torchvision 0.18+:** Training backend; `torch.compile()` available for CPU inference gains.
- **ONNX Runtime (optional export):** 1.5–2x CPU speedup over PyTorch `.pt` with no code change — primary optimization lever if FPS is insufficient.

### Expected Features

Research from established people counting products (Axis, Hikvision, RetailNext) and the project constraints produces a clear feature tier structure.

See [FEATURES.md](.planning/research/FEATURES.md) for full dependency tree and accuracy-as-a-feature analysis.

**Must have (table stakes):**
- Real-time in/out counter and current occupancy (entered − exited)
- Counting line with configurable position (normalized coords, not hardcoded pixels)
- Per-person track ID assignment to prevent double-counting
- Bounding box visualization on live video feed
- REST API: `GET /stats`, `GET /health`, `POST /reset`
- REST API: historical counts query (requires SQLite persistence)
- Web dashboard: live counter display and live video feed
- Session reset via API and dashboard button
- Configurable detection confidence threshold
- FPS/latency indicator in dashboard or health endpoint

**Should have (differentiators):**
- Hourly/daily/weekly aggregate charts
- Peak occupancy tracking (derived from existing time-series)
- CSV export (`GET /export?from=...&to=...`)
- Occupancy threshold alerts (webhook/email for capacity events)
- WebSocket push to replace polling
- Camera reconnect with exponential backoff
- API key authentication for external exposure
- Staleness indicator on dashboard (heartbeat + `last_updated` timestamp)

**Defer to v2+:**
- Multi-zone/multi-line counting (complex state management)
- Dwell-time and flow-rate metrics (per-track timing, high complexity)
- Annotated event video recording (storage-intensive, different product)
- Model hot-swap without restart (version management overkill for v1)
- Multi-tenant SaaS, mobile native app, custom training UI

**Anti-features (explicitly excluded):**
- Face recognition, demographic inference, per-person re-identification — privacy/legal risk, explicitly out of scope.
- GPU-only inference path — hardware constraint.
- Full DVR/video recording — scope creep into surveillance product.

### Architecture Approach

The system uses a single-process, multi-thread architecture: the video processing pipeline runs synchronously on the main thread (capture → detect → track → count → visualize), and the FastAPI server runs on a daemon thread sharing a `threading.Lock`-protected `CounterState` object. This is the correct pattern at single-camera, CPU-only scale — no message broker, no IPC, no separate processes needed. The counting line is defined in normalized coordinates (0.0–1.0) and converted to pixels per frame to survive resolution changes. Track IDs have explicit lifecycle management: a "counted" set is pruned when tracks expire and cleared on session reset.

See [ARCHITECTURE.md](.planning/research/ARCHITECTURE.md) for full component boundary table, data flow, interface contracts, and anti-patterns.

**Major components:**
1. **Frame Capture** — `cv2.VideoCapture`; raw BGR frames to detection engine.
2. **Detection Engine** — YOLO11n inference, person class filter, NMS; bounding boxes to tracker.
3. **Tracker** — ByteTrack IoU matching + Kalman; persistent `(track_id, bbox, centroid)` to counting logic and visualization.
4. **Counting Logic** — centroid-line crossing state machine with crossing zone (not single-pixel line); emits `CrossingEvent {track_id, direction, timestamp}`.
5. **Counter State** — thread-safe in-memory totals; write path from counting logic, read path from REST API.
6. **Visualization Layer** — annotated frames with bounding boxes, track IDs, counting line, counter overlay; optional MJPEG stream.
7. **REST API Server** — FastAPI on daemon thread; `/stats`, `/reset`, `/health`, optional `/stream`.
8. **Web Dashboard** — Streamlit; polls API for live stats and video.

**Component build order (strict dependency chain):** Frame Capture → Detection Engine → Tracker → Counting Logic → Counter State → Visualization → REST API → Web Dashboard.

### Critical Pitfalls

See [PITFALLS.md](.planning/research/PITFALLS.md) for full analysis including phase-specific warning table.

1. **ID switching causes double-counting** — Tracker drops and reassigns IDs at occlusion; person crosses line twice under two IDs. Prevent with: `max_age` tuning, minimum track length gate (≥5 frames before count-eligible), per-track crossing cooldown, and crossing zone (not single pixel).
2. **Direction logic wrong under oblique camera angles** — Simple centroid-before/after logic fails when centroids oscillate near the line boundary. Use a crossing zone (±20px) requiring full transition, not instantaneous sign flip.
3. **CPU throughput not profiled early** — YOLO11n at 640×640 is 100–300ms/frame on CPU depending on hardware. Benchmark full pipeline on target hardware before writing any application logic. Primary levers: ONNX export, 320×320 input, detect-every-N-frames with Kalman tracking on skipped frames.
4. **Fine-tuning dataset mismatches deployment camera angle** — COCO/CrowdHuman/MOT17 are predominantly street-level. Overhead cameras see head/shoulder blobs, not upright silhouettes. Audit angle distribution before dataset selection; include actual deployment-camera frames in fine-tuning validation.
5. **Occupancy state lost on restart** — In-memory counters reset to zero on crash or redeploy. Use event sourcing: append every `{timestamp, direction, track_id}` to SQLite as it occurs; derive current count by replaying log at startup. Design this from day one, not as a retrofit.

---

## Implications for Roadmap

Based on the architecture dependency chain and the pitfall analysis, a clear phase structure emerges. The pipeline must be validated for accuracy before the API or dashboard is built — building the presentation layer on top of a broken counter wastes effort and creates false confidence.

### Phase 1: Foundation and Environment Setup
**Rationale:** No development can proceed without verified project scaffolding, working dependencies, and a confirmed baseline model inference on target hardware. This phase de-risks the CPU throughput question (Pitfall 3) on day one.
**Delivers:** Repo structure, `requirements.txt` pinned, YOLO11n loading and running inference on a test image/video, FPS benchmark result on target hardware, decision on inference resolution (320/416/640) and whether ONNX export is needed from the start.
**Avoids:** Discovering CPU throughput gap after significant application code is written (Pitfall 3).
**Research flag:** Standard setup — no additional phase research needed.

### Phase 2: Dataset and Model Fine-Tuning
**Rationale:** The model must be validated for the deployment camera angle before the tracking and counting pipeline is built. If the model cannot detect overhead pedestrians reliably, every downstream component is worthless. This phase must resolve Pitfall 4 before any pipeline work.
**Delivers:** Dataset sourced and audited for angle distribution (including overhead data: PETS2009, UCF-QNRF, or deployment-camera frames); YOLO11n fine-tuned; mAP evaluated on a held-out validation set that includes actual deployment-camera frames; decision on whether base YOLO11n is sufficient or overhead-specific fine-tuning is required.
**Uses:** Ultralytics fine-tuning CLI, CrowdHuman / PETS2009 / UCF-QNRF, aggressive augmentation (perspective transforms, scale variation).
**Avoids:** Model trained on wrong angle data deployed silently (Pitfall 4); fine-tuning overfit on small dataset (Pitfall 10).
**Research flag:** Needs phase research — overhead pedestrian dataset availability and PETS2009/UCF-QNRF current access needs verification before planning this phase in detail.

### Phase 3: Core Detection and Tracking Pipeline
**Rationale:** With a validated model, build the frame-to-frame pipeline in strict dependency order: capture → detect → track. Validate tracking quality (ID switch rate) with test video before counting logic is added. This phase establishes the pipeline foundation that all subsequent work depends on.
**Delivers:** Working video capture loop, detection engine filtering to person class, ByteTrack integration with persistent IDs, visualization of bounding boxes and track IDs on live/recorded video, FPS confirmed acceptable under full pipeline load.
**Uses:** OpenCV `cv2.VideoCapture`, YOLO11n `.track()`, ByteTrack via Ultralytics.
**Avoids:** Anti-pattern of counting raw detections without tracking (ARCHITECTURE anti-pattern 1); model loaded inside frame loop (anti-pattern 3).
**Research flag:** Standard patterns — Ultralytics ByteTrack integration is well-documented; no additional research needed.

### Phase 4: Counting Logic and Accuracy Validation
**Rationale:** This is the highest-risk logic phase. Counting line crossing must use a crossing zone (not single pixel), foot-point centroid (not bbox center), track lifecycle management, and minimum track length gates. Accuracy must be validated against ground-truth annotated test videos before the API is built.
**Delivers:** Counting line crossing detection with direction (in/out); crossing zone with configurable width; foot-point centroid; track lifecycle management (counted set, pruning on track expiry, reset on session reset); ground truth evaluation script; accuracy result meeting target threshold (e.g., <5% error rate).
**Addresses:** In/out counter, current occupancy, configurable counting line position, session reset (FEATURES.md table stakes).
**Avoids:** ID switching double-counting (Pitfall 1); direction logic wrong under oblique angles (Pitfall 2); wrong reference point / centroid vs. foot-point (Pitfall 8); stationary ghost tracks (Pitfall 6); accuracy metric defined too late (Pitfall 7).
**Research flag:** No additional research needed — patterns are well-established; implementation validation (accuracy testing) is the gate.

### Phase 5: Persistence and REST API
**Rationale:** Once the counter is accurate, expose it. Persistence must be designed before the API because the event log is the source of truth — derive current count from the log at startup, not from a volatile in-memory variable. This phase delivers the full external interface.
**Delivers:** SQLite event log (`{timestamp, direction, track_id}`); counter state derived from log at startup; `GET /stats`, `GET /health`, `POST /reset`, `GET /history` endpoints; FastAPI on daemon thread with `threading.Lock` protecting shared state; optional MJPEG stream endpoint.
**Uses:** FastAPI, uvicorn, SQLite stdlib.
**Avoids:** Occupancy state lost on restart (Pitfall 5); blocking pipeline thread with API calls (ARCHITECTURE anti-pattern 2).
**Research flag:** Standard patterns — FastAPI + threading pattern is well-documented; no additional research needed.

### Phase 6: Web Dashboard and Operator UX
**Rationale:** Dashboard is built last because it depends on a stable REST API contract. Streamlit allows rapid single-file implementation. This phase also delivers the configurable counting line UI and the staleness indicator required to make the dashboard operationally trustworthy.
**Delivers:** Streamlit dashboard with live counter, live video feed, FPS indicator, session reset button, configurable counting line position UI, `last_updated` staleness indicator; configurable confidence threshold setting.
**Addresses:** All dashboard table stakes from FEATURES.md.
**Avoids:** Dashboard showing stale data without indication (Pitfall 12).
**Research flag:** Standard patterns — Streamlit is well-documented; no additional research needed.

### Phase 7: Differentiators and Hardening
**Rationale:** Post-MVP enhancements once the core system is validated and deployed. Ordered by value/effort ratio.
**Delivers:** Hourly/daily/weekly aggregate charts; peak occupancy tracking; CSV export; camera reconnect with exponential backoff; WebSocket push (replace polling); API key authentication; occupancy threshold alerts (webhook/email).
**Addresses:** All FEATURES.md "should have" differentiators.
**Avoids:** No graceful stream interruption handling (Pitfall 9).
**Research flag:** WebSocket push implementation and alert/notification delivery may benefit from a targeted phase research pass before planning.

### Phase Ordering Rationale

- **Phases 1-4 form a hard dependency chain:** each phase's output is required as input for the next. Do not parallelize these.
- **Phase 2 (fine-tuning) gates everything:** a model that cannot detect overhead pedestrians invalidates all pipeline work. This is the highest-value early gate.
- **Phase 5 (persistence) is designed before API** because the event log must be the source of truth from day one — retrofitting event sourcing onto an in-memory design causes data loss bugs.
- **Phase 6 (dashboard) is last** because it depends on a stable API contract. Building dashboards before the counter is trusted wastes effort.
- **Phase 7 is deliberately deferred** — all differentiators assume the core counter is accurate and the operator interface is functional.

---

### Research Flags

Phases likely needing `/gsd:research-phase` during planning:
- **Phase 2 (Dataset and Fine-Tuning):** Overhead pedestrian dataset availability (PETS2009, UCF-QNRF) and current access paths need verification. Fine-tuning hyperparameter recommendations for YOLO11n on small domain-specific datasets may need current documentation lookup.
- **Phase 7 (Differentiators/Hardening):** WebSocket push pattern with Streamlit (or alternative frontend approach) and alert/notification delivery (webhook format, email via SMTP vs. third-party) would benefit from targeted research before planning.

Phases with standard patterns (skip research-phase):
- **Phase 1:** Standard Python project setup and dependency installation.
- **Phase 3:** Ultralytics ByteTrack integration is well-documented with stable API.
- **Phase 4:** Counting line crossing algorithm is established; implementation validation is the gate, not research.
- **Phase 5:** FastAPI + SQLite + threading patterns are well-documented.
- **Phase 6:** Streamlit dashboard development is well-documented.

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM | Core choices (YOLO11n, ByteTrack, FastAPI, SQLite, Streamlit) are high-confidence. Exact version pins (PyTorch 2.3+, ultralytics 8.3+, Streamlit 1.35+) should be verified on PyPI before use — web tools unavailable during research. ONNX export speedup claim needs benchmark validation on target hardware. |
| Features | MEDIUM | Feature set derived from established commercial systems and project constraints. High confidence on table stakes and anti-features. Differentiator priority ordering is opinionated and should be validated with stakeholders. |
| Architecture | MEDIUM-HIGH | Single-process multi-thread pattern, counting line crossing algorithm, track lifecycle management, and interface contracts are all well-established patterns. Specific Ultralytics API signatures (`solutions.ObjectCounter`, `.track()` output format) should be verified against current docs before implementation. |
| Pitfalls | MEDIUM-HIGH | Tracking pitfalls (ID switching, direction logic, ghost tracks) are well-documented in MOT literature — high confidence. CPU throughput risk is hardware-specific — must be benchmarked, not estimated. Dataset angle mismatch risk is established but solution (overhead-specific data sourcing) needs current availability verification. |

**Overall confidence:** MEDIUM

### Gaps to Address

- **CPU inference FPS on target hardware:** Must be benchmarked (capture → resize → inference → track → draw) before any application code is written. Cannot be estimated from training data alone — hardware varies too widely.
- **ByteTrack vs. alternative tracker for overhead view:** Research recommends ByteTrack as the default, but whether it outperforms SORT or BoT-SORT for top-down pedestrian scenes specifically has not been empirically verified for this project. Run a comparison experiment in Phase 3 with test video from the actual camera.
- **ONNX vs. OpenVINO speedup on target CPU:** The 1.5–2x speedup estimate for ONNX Runtime is well-supported, but the specific gain on the deployment machine's CPU architecture should be measured in Phase 1 if real-time throughput is marginal.
- **Overhead pedestrian dataset availability:** PETS2009, UCF-QNRF, and CrowdHuman were available as of August 2025. Verify current access and license terms before planning Phase 2.
- **`ultralytics.solutions.ObjectCounter` API stability:** Ultralytics moves fast. Verify the API surface of `ObjectCounter` against current docs before using it in Phase 4; the documented fallback (30-line centroid crossing implementation) is the safe path if the API has changed.

---

## Sources

### Primary (HIGH confidence)
- ByteTrack paper: "ByteTrack: Multi-Object Tracking by Associating Every Detection Box" (ECCV 2022) — tracking architecture and pitfall rationale
- MOT Challenge benchmarks (motchallenge.net) — tracker comparison and accuracy metric definitions
- GDPR/CCPA regulatory requirements — anti-feature justification for face/demographic features

### Secondary (MEDIUM confidence)
- Ultralytics YOLO11 documentation (docs.ultralytics.com) — training data knowledge through Aug 2025; verify current API before use
- FastAPI documentation (fastapi.tiangolo.com) — API server pattern; version-specific details need PyPI verification
- Established commercial people counting systems (Axis Communications, Hikvision, RetailNext) — feature landscape benchmarking
- CrowdHuman, PETS2009, UCF-QNRF dataset publications — overhead pedestrian data sourcing

### Tertiary (LOW confidence — needs validation)
- CPU inference FPS estimates (YOLO11n 15–25 FPS on modern i7) — hardware-dependent, must be benchmarked on actual deployment machine
- ONNX Runtime 1.5–2x speedup estimate — must be verified on target hardware
- Streamlit 1.35+ real-time component support — verify current version and WebSocket/SSE capability

---
*Research completed: 2026-03-18*
*Ready for roadmap: yes*

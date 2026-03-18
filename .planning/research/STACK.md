# Technology Stack

**Project:** PeopleCounter
**Researched:** 2026-03-18
**Research mode:** Ecosystem (training data only — web tools unavailable)

---

## Recommended Stack

### Detection Model

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| ultralytics (YOLO11n) | 8.3.x | Person detection from video frames | YOLO11n is the current-gen nano model from Ultralytics, superseding YOLOv8n in late 2024. It's the smallest/fastest variant (2.6M params), designed explicitly for CPU-constrained inference. Pretrained on COCO (class 0 = person). Native PyTorch training loop, direct fine-tuning API. |

**Confidence: MEDIUM** — YOLO11 released Oct 2024, well within training data. Version pinned to 8.3.x family; exact latest patch requires PyPI verification.

**Why NOT YOLOv8n:** YOLO11n is a direct drop-in replacement from the same library, same API, ~10% faster inference with comparable mAP. No reason to use the older generation.

**Why NOT RT-DETR / DETR:** Transformer-based detectors are significantly slower on CPU. RT-DETR nano is still 3-5x slower than YOLO11n on CPU. Wrong tradeoff for this use case.

**Why NOT MobileNet + SSD:** Older paradigm. Worse mAP-per-millisecond than current YOLO variants on CPU. Fine-tuning ecosystem less mature.

**Why NOT TorchVision FasterRCNN:** Two-stage detector, unacceptably slow on CPU for real-time (typically 1-3 FPS vs 15-25 FPS for YOLO11n on modern CPU hardware).

---

### Core Framework

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| PyTorch | 2.3+ | Training, fine-tuning, inference backend | Mandated by project. 2.3 introduced stable torch.compile() improvements relevant to CPU inference. |
| torchvision | 0.18+ | Data transforms, augmentation utilities | Matches PyTorch 2.3. Used for dataset preprocessing pipeline. |

**Confidence: MEDIUM** — PyTorch 2.3 released April 2024, within training data. Version 2.4/2.5 may be current; verify at pytorch.org before pinning.

---

### Object Tracking

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| ultralytics built-in tracker (ByteTrack) | bundled with ultralytics | Frame-to-frame person ID assignment | ByteTrack is included in ultralytics and requires zero additional dependencies. It's IoU-based (no appearance model), which means CPU-friendly — no embedding extraction. ByteTrack ranked #1 on MOT17/20 benchmarks at time of publication and remains competitive in 2024-2025. |

**Confidence: HIGH** — ByteTrack integration in ultralytics is well-documented, stable since YOLOv8 era. IoU-only tracking is the right call for CPU: no ReID model overhead.

**Why NOT DeepSORT:** DeepSORT requires a separate appearance embedding model (ReID network) at every frame. On CPU this doubles inference time. The ReID model often runs slower than the detector itself. Overkill for a fixed-overhead entry camera where appearance is less critical than position.

**Why NOT BoT-SORT:** BoT-SORT improves on ByteTrack with camera motion compensation and optional ReID. Camera motion is negligible for a ceiling-mounted static camera. The optional ReID makes it DeepSORT-equivalent overhead. No advantage in this scenario.

**Why NOT StrongSORT / OC-SORT (external libs):** Require separate installation, separate maintenance burden, and don't integrate natively with ultralytics pipeline. ByteTrack via ultralytics is the path of least resistance with equivalent or better accuracy for static-camera scenarios.

---

### Counting Line Logic

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| ultralytics Solutions (`solutions.ObjectCounter`) | bundled | Counting line / virtual line cross detection | Ultralytics ships a `solutions` module with a ready-made `ObjectCounter` class that handles virtual line definition, track-ID crossing detection, and in/out counting. Avoids reimplementing centroid trajectory logic. |

**Confidence: MEDIUM** — `ultralytics.solutions` module was introduced in YOLOv8 era and extended through 2024. The ObjectCounter API is documented but should be verified against current API docs before use — Ultralytics moves fast and API surfaces can shift between minor versions.

**Fallback if API changed:** Implement counting manually. Core algorithm: maintain `dict[track_id -> last_centroid]`, check if line segment from `last_centroid` to `current_centroid` crosses the counting line using standard 2D line intersection math. This is ~30 lines of Python and does not require any library.

---

### Video Capture

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| OpenCV (`cv2`) | 4.9+ | Camera frame capture, frame decoding, visualization | Industry standard for video I/O in Python. RTSP, USB camera, and file sources all use `cv2.VideoCapture`. Also used for drawing bounding boxes, tracks, and counting line overlay on frames. |

**Confidence: HIGH** — OpenCV is the unambiguous standard for this use case. No alternative is viable.

**Why NOT imageio / decord:** imageio is for files, not live streams. decord is a fast video decoder but lacks camera capture and real-time stream support. Neither has cv2's ecosystem for drawing/visualization.

---

### Dataset & Fine-tuning

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Roboflow (export only, no SDK dependency) | — | Source of labeled pedestrian detection datasets | Roboflow Universe hosts pre-labeled pedestrian/person detection datasets in YOLO format. Download and export locally. Do NOT add `roboflow` as a runtime dependency — it's a data-sourcing step only. |
| `ultralytics` fine-tuning CLI / Python API | bundled | Fine-tune YOLO11n on custom dataset | `model.train(data='dataset.yaml', epochs=50, imgsz=640)` is the full fine-tuning API. No custom training loop needed for fine-tuning. |

**Confidence: MEDIUM** — Roboflow Universe is the de facto source for labeled CV datasets in YOLO format as of 2024. Dataset format (YOLO `.txt` labels + `data.yaml`) is stable.

**Public datasets to use (no Roboflow dependency needed):**
- **CrowdHuman** — 15K images, dense pedestrian annotations, CC license. Best for overhead/door-entry scenarios.
- **WiderPerson** — 13K images, diverse pedestrian scenarios.
- **MOT17/MOT20 frames** — if overhead view tracking data needed.

**Confidence: MEDIUM** — These datasets were active and available as of August 2025. Verify availability at time of download.

---

### REST API

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| FastAPI | 0.111+ | REST API serving count statistics | FastAPI is the current standard for Python ML serving APIs. Async-native, auto-generates OpenAPI docs, minimal boilerplate. Works well alongside a background processing loop (asyncio + background task pattern). |
| uvicorn | 0.29+ | ASGI server for FastAPI | Standard companion to FastAPI. Single-worker is sufficient for this use case (one camera, lightweight load). |

**Confidence: HIGH** — FastAPI + uvicorn is the de facto Python API stack for ML projects as of 2024-2025. Versions are representative but verify latest stable on PyPI.

**Why NOT Flask:** No async support without extensions, worse performance for concurrent requests. FastAPI is strictly superior for new projects.

**Why NOT Django REST Framework:** Massive overhead for a simple stats endpoint. Wrong tool.

---

### Web Dashboard

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| Streamlit | 1.35+ | Real-time monitoring dashboard | Streamlit is the standard for Python ML dashboards with minimal frontend work. `st.empty()` + polling or WebSocket mode allows live count display. Runs in the same Python process or as a separate service. Single-file implementation. |

**Confidence: MEDIUM** — Streamlit 1.35+ introduced improved real-time component support. Verify current version. Alternative is Gradio, but Streamlit has better layout control for dashboards.

**Why NOT React/Vue frontend:** Requires separate build toolchain, frontend expertise, and deployment complexity. Streamlit delivers 90% of the value at 10% of the effort for an internal monitoring dashboard.

**Why NOT Grafana:** Grafana requires a time-series database (InfluxDB/Prometheus) as data source. Adds operational complexity not justified for a single-camera system. Appropriate if this scales to multi-camera fleet.

---

### Data Persistence

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| SQLite (via Python `sqlite3`) | stdlib | Store count events (timestamp, direction, total) | No external dependencies, zero ops overhead, sufficient for single-camera event rate (typically <100 events/hour). File-based, portable, queryable with standard SQL. |

**Confidence: HIGH** — SQLite is the correct choice for this data volume and deployment context. PostgreSQL would be overengineering.

---

### Metrics & Evaluation

| Technology | Version | Purpose | Why |
|------------|---------|---------|-----|
| `motmetrics` | 1.4+ | MOTA/MOTP/IDF1 tracking evaluation | Standard library for MOT (Multiple Object Tracking) benchmark metrics. Used to evaluate tracker accuracy against ground truth annotations. |
| NumPy | 1.26+ / 2.0+ | Counting accuracy metrics, array ops | Required by PyTorch/OpenCV anyway. Use directly for computing counting precision/recall against ground truth counts. |

**Confidence: MEDIUM** — motmetrics is the standard for tracking evaluation. Version reflects 2024 state; verify on PyPI.

---

## Complete Dependencies Summary

```
# Core inference + training
ultralytics>=8.3.0     # YOLO11n + ByteTrack + ObjectCounter + training API
torch>=2.3.0           # PyTorch backend (CPU)
torchvision>=0.18.0    # Augmentation transforms

# Video I/O
opencv-python>=4.9.0   # Camera capture, drawing, visualization

# API
fastapi>=0.111.0       # REST API
uvicorn>=0.29.0        # ASGI server

# Dashboard
streamlit>=1.35.0      # Monitoring UI

# Evaluation
motmetrics>=1.4.0      # Tracking metrics

# Utilities (likely already installed as transitive deps)
numpy>=1.26.0
pillow>=10.0.0
pyyaml>=6.0            # data.yaml parsing
```

**What to NOT install:**
- `tensorflow` — wrong framework, conflicts
- `detectron2` — complex install, GPU-optimized, not worth the trouble on CPU
- `deepsort-realtime` or `deep-sort-realtime` — DeepSORT adds ReID overhead, ByteTrack is sufficient
- `roboflow` (as runtime dep) — only needed for dataset download, not inference

---

## Alternatives Considered

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| Detection model | YOLO11n (ultralytics) | YOLOv8n | YOLO11n is strictly newer, same API, faster on CPU |
| Detection model | YOLO11n (ultralytics) | RT-DETR nano | 3-5x slower on CPU, transformer overhead not justified |
| Detection model | YOLO11n (ultralytics) | MobileNet+SSD | Older paradigm, worse mAP/speed on CPU |
| Tracking | ByteTrack (ultralytics built-in) | DeepSORT | ReID model doubles CPU load, no meaningful accuracy gain for fixed camera |
| Tracking | ByteTrack (ultralytics built-in) | BoT-SORT | Camera motion compensation irrelevant for static ceiling cam |
| API | FastAPI | Flask | No async, lower throughput, no auto-docs |
| Dashboard | Streamlit | React + backend | Unnecessary frontend complexity for internal dashboard |
| Dashboard | Streamlit | Grafana | Requires time-series DB, overengineered for single camera |
| Database | SQLite | PostgreSQL | Overengineered, no justification at single-camera event rates |

---

## CPU Inference Performance Expectations

Based on YOLO11n benchmarks (training data, MEDIUM confidence — verify with actual hardware):

| Hardware | Expected FPS | Notes |
|----------|-------------|-------|
| Modern laptop CPU (Intel i7/i9, 8 cores) | 15-25 FPS | At 640x640, single thread |
| Budget/older CPU (Intel i5, 4 cores) | 8-15 FPS | At 640x640 |
| Raspberry Pi 4 | 3-5 FPS | Marginal for real-time |

For entry/exit counting, 10-15 FPS is typically sufficient — pedestrians move slowly relative to frame rate.

**Optimization levers if FPS is insufficient:**
1. Reduce `imgsz` to 320x320 (cuts inference ~4x, some mAP loss)
2. Use `torch.compile()` with `mode="reduce-overhead"` (PyTorch 2.0+ CPU gains)
3. Export to ONNX and use `onnxruntime` with CPU provider (often 1.5-2x faster than PyTorch CPU)
4. Reduce input resolution by cropping to door region (smaller detection area = faster)

---

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Detection model (YOLO11n) | MEDIUM | YOLO11 confirmed released Oct 2024; exact current version unverified (web unavailable) |
| PyTorch version | MEDIUM | 2.3 confirmed; 2.4/2.5 may be current — verify at pytorch.org |
| ByteTrack via ultralytics | HIGH | Stable, well-documented, no alternative needed |
| FastAPI + uvicorn | HIGH | Unchanged standard for Python APIs |
| OpenCV for video I/O | HIGH | Unambiguous standard, no viable alternative |
| SQLite for persistence | HIGH | Correct tool for data volume |
| Streamlit for dashboard | MEDIUM | Verify current version; Gradio is a viable alternative |
| ObjectCounter API | MEDIUM | API surface may have changed between ultralytics minor versions |
| motmetrics | MEDIUM | Active but slow-moving library; version verification recommended |

---

## Sources

- Ultralytics YOLO11 announcement and docs: https://docs.ultralytics.com/models/yolo11/ (unavailable at research time — verify)
- ByteTrack paper: "ByteTrack: Multi-Object Tracking by Associating Every Detection Box" (ECCV 2022)
- PyTorch official: https://pytorch.org (unavailable at research time — verify versions)
- FastAPI docs: https://fastapi.tiangolo.com (unavailable at research time — verify versions)
- MOT Challenge benchmarks: https://motchallenge.net

**Note:** Web and Context7 tools were unavailable during this research session. All findings are from training data (cutoff August 2025). Versions marked MEDIUM confidence should be verified against PyPI/official docs before pinning in requirements.txt.

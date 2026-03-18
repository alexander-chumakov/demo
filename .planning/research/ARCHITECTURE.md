# Architecture Patterns

**Domain:** Real-time people counting system (camera feed → detection → tracking → counting → API/dashboard)
**Researched:** 2026-03-18
**Confidence:** MEDIUM — based on training data knowledge of established open-source patterns (YOLOv8, ByteTrack, SORT). External verification was unavailable (network access restricted). Architecture patterns are well-established and stable as of mid-2025.

---

## Recommended Architecture

```
[Camera / Video File]
        |
        v
[Frame Capture Layer]        <-- cv2.VideoCapture, frame queue
        |
        v
[Detection Engine]           <-- YOLOv8-nano (PyTorch), person class only
        |  bounding boxes + confidences per frame
        v
[Tracker]                    <-- ByteTrack or SORT; assigns persistent IDs
        |  tracked objects: (id, bbox, centroid) per frame
        v
[Counting Logic]             <-- counting line / virtual gate; in/out state machine
        |  events: {id, direction, timestamp}
        v
[Counter State]              <-- in-memory counters: total_in, total_out, current_inside
        |
        +---> [Visualization Layer]   <-- annotated frames: boxes, tracks, counter overlay
        |             |
        |             v
        |     [Optional: MJPEG stream / saved video]
        |
        +---> [REST API Server]       <-- FastAPI; serves /stats, /stream endpoints
                      |
                      v
              [Web Dashboard]         <-- JS frontend; polls or SSE for live stats
```

---

## Component Boundaries

| Component | Responsibility | Inputs | Outputs | Communicates With |
|-----------|---------------|--------|---------|-------------------|
| **Frame Capture** | Read frames from camera/file at target FPS; buffer frames | Camera URL / file path | Raw BGR frames | Detection Engine |
| **Detection Engine** | Run YOLOv8-nano inference on each frame; filter person class; apply NMS | Raw frame | List of `(bbox, confidence)` per frame | Tracker |
| **Tracker** | Assign and maintain persistent IDs across frames using IoU + Kalman; handle occlusion | Detections per frame | List of `(track_id, bbox, centroid)` | Counting Logic, Visualization |
| **Counting Logic** | Determine when a tracked centroid crosses the counting line; record direction; deduplicate by track_id | Track list + counting line config | Crossing events `{track_id, direction, timestamp}` | Counter State |
| **Counter State** | Maintain running totals; thread-safe; source of truth for API | Crossing events | `{total_in, total_out, current_inside, last_updated}` | REST API, Visualization |
| **Visualization Layer** | Draw bounding boxes, track IDs, counting line, and counter overlay onto frames | Annotated frame inputs | Display frames / video output | Frame Capture loop (same thread) |
| **REST API Server** | Expose HTTP endpoints for stats and optional live stream; run in separate thread | Counter State (read) | JSON responses, MJPEG frames | Web Dashboard |
| **Web Dashboard** | Display live statistics; poll or use SSE for updates | REST API | Browser UI | REST API Server |

---

## Data Flow

### Per-Frame Pipeline (tight loop, runs on main thread)

```
Frame → Detection → Tracking → Counting Logic → update Counter State
                                              └→ Visualization → display/save
```

Each frame passes through detection and tracking synchronously. The counting logic checks centroid-line crossing and fires events. Counter state is updated atomically. Visualization annotates the frame with current state.

### Stats Query Flow (async, on demand)

```
Dashboard (browser) → HTTP GET /stats → REST API → read Counter State → JSON response
```

Counter state is shared between the pipeline thread and the API thread. Access must be protected with a lock (threading.Lock or equivalent) to prevent race conditions.

### Optional Live Video Stream Flow

```
Pipeline thread → annotated frame → in-memory buffer → MJPEG endpoint → browser
```

---

## Counting Line Logic

The counting line is a virtual horizontal or vertical line segment placed at the entry/exit point (e.g., door threshold). The logic:

1. For each tracked object, store the centroid position from the previous frame.
2. When the centroid crosses the line between frames, record the direction.
3. Track which `track_id` values have already been counted to prevent double-counting.
4. Direction is determined by which side of the line the centroid moved from/to.

```
prev_side = sign(prev_centroid.y - line.y)
curr_side = sign(curr_centroid.y - line.y)
if prev_side != curr_side:
    direction = "in" if curr_side == 1 else "out"
    if track_id not in counted_ids:
        fire_event(track_id, direction)
        counted_ids.add(track_id)
```

Counted IDs set must be pruned as tracks expire (tracker signals track death).

---

## Patterns to Follow

### Pattern 1: Single-Process, Multi-Thread Architecture

**What:** Run the video pipeline on the main thread. Run the REST API server on a background daemon thread. Share Counter State via a thread-safe data structure.

**When:** Single-camera, CPU-only, moderate throughput (< 30 FPS). Avoids IPC complexity.

**Why:** Keeps the system simple and debuggable. No message broker, no sockets, no separate processes needed at this scale.

```
Main thread:    cap.read() → detect → track → count → visualize → repeat
Daemon thread:  uvicorn.run(app)  (FastAPI)
Shared:         CounterState (with threading.Lock)
```

### Pattern 2: Configurable Counting Line

**What:** Define the counting line in a config file (e.g., `config.yaml`) as normalized coordinates (0.0-1.0 relative to frame dimensions), not pixel values.

**When:** Always — camera resolution may change; top-down door cameras vary in placement.

**Why:** Avoids hardcoded pixel coordinates that break when resolution changes. Normalized coords survive resize.

```yaml
counting_line:
  start: [0.1, 0.5]  # x, y normalized
  end:   [0.9, 0.5]
  direction_in: "top_to_bottom"
```

### Pattern 3: Track ID Lifecycle Management

**What:** Maintain a set of "counted" track IDs. When the tracker signals a track is lost/dead, remove its ID from active tracks (but keep in counted set until reset). Prune counted set on session reset.

**When:** Always — without this, a person who re-enters the frame gets double-counted.

**Why:** Trackers like ByteTrack hold tracks in a "lost" state briefly before purging. Counting must happen exactly once per track-line crossing.

### Pattern 4: Frame Skip for CPU Budget

**What:** Process every Nth frame for detection; run tracking on all frames with lightweight IoU-only update on skipped frames.

**When:** If CPU cannot sustain real-time at full FPS (30 FPS is difficult on CPU for YOLOv8-nano end-to-end).

**Why:** Detection is the most expensive step. Tracking is cheap. At a door, objects move slowly enough that detecting every 2-3 frames is sufficient.

```python
if frame_idx % DETECT_EVERY_N == 0:
    detections = model(frame)
else:
    detections = []  # tracker uses Kalman prediction only
tracker.update(detections)
```

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Counting on Raw Detections Without Tracking

**What:** Counting bounding box crossings from per-frame detections directly (no persistent IDs).

**Why bad:** Detections flicker frame-to-frame. A single person causes multiple crossing events. Accuracy collapses at any occlusion or detection miss.

**Instead:** Always use a tracker to assign persistent IDs. Count only on ID-based state transitions.

### Anti-Pattern 2: Blocking the Pipeline Thread with API Calls

**What:** Serving HTTP requests from the same thread as the video processing loop (e.g., using Flask in threaded=False mode inside the loop).

**Why bad:** Any API call blocks frame processing, introducing latency spikes and dropped frames.

**Instead:** Run the API server in a background thread (or asyncio task). Never block the frame loop on I/O.

### Anti-Pattern 3: Loading Model Inside the Frame Loop

**What:** Calling `YOLO("model.pt")` inside the per-frame processing function.

**Why bad:** Model loading takes seconds. Even a single accidental re-load per frame makes the system unusable.

**Instead:** Load model once at startup, keep as a module-level or class-level singleton.

### Anti-Pattern 4: Pixel-Hardcoded Counting Line

**What:** `LINE_Y = 360` hardcoded for 720p.

**Why bad:** Breaks silently when camera delivers 480p or 1080p. Line is in wrong position, counting fails.

**Instead:** Use normalized coordinates (0.0-1.0), convert to pixels per frame: `line_y = int(LINE_Y_NORM * frame.shape[0])`.

### Anti-Pattern 5: Unbounded Counted IDs Set

**What:** Appending track IDs to a set indefinitely, never pruning.

**Why bad:** Set grows unbounded in long-running deployments. Minor memory issue, but also signals poor lifecycle management.

**Instead:** Prune IDs from "active" tracking set when tracker reports track expired. Keep separate "session counted" set that resets on explicit reset endpoint call.

---

## Component Build Order (Dependencies)

The system has a strict dependency chain. Build in this order:

```
1. Frame Capture               (no dependencies)
        ↓
2. Detection Engine            (depends on: frame capture output format)
        ↓
3. Tracker                     (depends on: detection output format)
        ↓
4. Counting Logic              (depends on: tracker output + config)
        ↓
5. Counter State               (depends on: counting logic events)
        ↓
6. Visualization Layer         (depends on: tracker output + counter state; can develop in parallel with 4-5)
        ↓
7. REST API Server             (depends on: counter state interface being stable)
        ↓
8. Web Dashboard               (depends on: REST API contract)
```

Parallel tracks possible:
- **ML track** (1-5): Core pipeline. Can be validated with saved video files before integrating live camera.
- **Data/Training track**: Dataset preparation and model fine-tuning can proceed independently while ML pipeline is scaffolded.
- **Web track** (7-8): Can be mocked against a static counter state while ML pipeline is developed.

---

## Scalability Considerations

| Concern | At 1 camera (current scope) | At 10 cameras | At 100 cameras |
|---------|----------------------------|---------------|----------------|
| Inference throughput | Single process, CPU, 5-15 FPS practical | Per-camera process or thread pool; GPU needed | Dedicated inference servers; GPU cluster |
| State management | In-memory dict + lock | In-memory per process | Shared DB (Redis or Postgres) |
| API | Single FastAPI instance | Same, routes expose per-camera stats | API gateway + service mesh |
| Dashboard | Poll or SSE from single server | Same | WebSocket push from event bus |

For this project (single camera, CPU-only), the single-process multi-thread pattern is correct. Do not over-engineer toward multi-camera now.

---

## Key Interface Contracts

### Frame Capture → Detection Engine
```python
frame: np.ndarray  # shape (H, W, 3), dtype uint8, BGR
```

### Detection Engine → Tracker
```python
detections: List[Detection]
# Detection: {bbox: [x1, y1, x2, y2], confidence: float, class_id: int}
# Only class_id == 0 (person) passed through
```

### Tracker → Counting Logic + Visualization
```python
tracks: List[Track]
# Track: {track_id: int, bbox: [x1, y1, x2, y2], centroid: (cx, cy), is_confirmed: bool}
```

### Counting Logic → Counter State
```python
event: CrossingEvent
# CrossingEvent: {track_id: int, direction: Literal["in", "out"], timestamp: float}
```

### Counter State → REST API
```python
stats: CounterStats
# CounterStats: {total_in: int, total_out: int, current_inside: int, last_updated: float}
```

### REST API Endpoints (minimum viable)
```
GET  /stats         → CounterStats JSON
POST /reset         → Reset counters
GET  /health        → {status: "ok"}
GET  /stream        → MJPEG stream (optional, CPU cost)
```

---

## Sources

- Architecture based on established patterns in YOLOv8 + ByteTrack/SORT open-source implementations (training data knowledge, HIGH confidence for structural patterns)
- Counting line logic: standard centroid-crossing technique used in OpenCV counting tutorials and Ultralytics object counting guide
- Thread-safety patterns: Python threading + FastAPI/uvicorn standard practice
- Confidence note: External web access was unavailable during research. All patterns are well-established and stable. Specific API signatures for Ultralytics YOLO and ByteTrack should be verified against their current docs before implementation.

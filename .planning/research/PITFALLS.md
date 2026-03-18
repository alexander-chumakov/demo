# Domain Pitfalls: People Counting Systems

**Domain:** Video-based people counting — detection + tracking + counting line
**Project:** PeopleCounter (CPU-only, fine-tuned model, single overhead camera)
**Researched:** 2026-03-18
**Confidence:** MEDIUM — based on established patterns in CV tracking literature and common failure modes; web verification unavailable in this session

---

## Critical Pitfalls

Mistakes that cause rewrites, systematic count errors, or fundamental design rethinks.

---

### Pitfall 1: ID Switching Causes Double-Counting

**What goes wrong:** A tracker assigns a new ID to a person mid-path (occlusion, detection gap, lighting change). The person crosses the counting line twice under two different IDs — counted twice.

**Why it happens:** Trackers like SORT/ByteTrack use IoU-based matching. When a detection is missed for several frames (e.g., person momentarily behind a door frame, crowd occlusion), the track is dropped and a fresh ID is assigned when the person reappears. If the person is near or straddling the counting line at the moment of ID reassignment, the count logic fires again.

**Consequences:** Systematic overcounting in high-traffic or narrow-entrance scenarios. The error compounds silently — no obvious visual signal in the dashboard.

**Prevention:**
- Tune tracker parameters: increase `max_age` (frames to keep a dead track alive) and `min_hits` before confirming a new track as "real"
- Use Re-ID features (appearance embedding) in addition to IoU if CPU budget allows — StrongSORT or BoT-SORT have lightweight options
- Add a per-track "crossing cooldown" — once a track ID crosses the line, suppress another crossing event for N frames (prevents double-fire on the same ID)
- Set a minimum track length (e.g., track must exist for at least 5 frames) before it is eligible to trigger a count

**Warning signs:**
- Count totals grow faster than observed entries when replaying test video
- Dashboard "inside" count drifts negative over time in balanced in/out scenarios
- Multiple bounding boxes visible on the same person in the visualization

**Phase:** Tracking implementation and counting logic phases — validate with a "crossing test" scenario before considering the feature complete.

---

### Pitfall 2: Counting Line Direction Logic Is Incorrect Under Real Camera Angles

**What goes wrong:** The entry/exit direction is determined by which side of the line the centroid was on before vs. after crossing. With an overhead camera that is not perfectly perpendicular to foot traffic, the approach vector is oblique. People who are "just passing near" the line (but not crossing) trigger false counts, and people crossing at shallow angles get counted in the wrong direction.

**Why it happens:** Simple centroid-before/centroid-after logic assumes the line is crossed cleanly and the centroid path is roughly perpendicular. In practice, centroids can oscillate around the line boundary due to bounding box jitter, especially for slow-moving or stationary people.

**Consequences:** Entry/exit direction is reversed or random for a portion of people, making the "inside count" useless.

**Prevention:**
- Use a **crossing zone**, not a single pixel line. Require the centroid to transition from one side zone to the other (e.g., 20px on each side) to confirm a crossing — prevents jitter false triggers
- Track the centroid trajectory vector (last N positions) and check that the overall motion direction aligns with the expected crossing direction
- Place the counting line away from the door frame edge — in the middle of the clear passage where movement direction is unambiguous
- In calibration phase, record the actual camera angle and document the expected crossing direction vector; use this to validate the line placement

**Warning signs:**
- "Inside" count goes negative during testing
- Visual replay shows people near the line being counted without clearly crossing it
- Count accuracy drops when people move slowly or pause near the entrance

**Phase:** Counting line design must be validated in the pipeline integration phase, before any accuracy metric work begins.

---

### Pitfall 3: CPU Throughput Not Profiled Early — Pipeline Bottleneck Discovered Late

**What goes wrong:** Model inference, pre/post-processing, and tracking are each fast individually but together exceed the frame budget (e.g., 30ms budget for ~30 FPS). The system falls behind the live video stream, accumulates a buffer, and then either drops frames silently or adds unbounded latency.

**Why it happens:** Each component is benchmarked in isolation. Composition overhead (numpy operations, format conversions between detector output and tracker input, drawing bounding boxes) is not measured until integration. On CPU, YOLOv8-nano at default input size (640x640) runs ~100–300ms per frame depending on hardware — already well below real-time.

**Consequences:** Either the system processes a stale frame (by the time it counts, the person has long since passed) or it drops frames and misses crossings entirely. Accuracy degrades in proportion to lag.

**Prevention:**
- **Benchmark the full pipeline on target hardware before writing any application logic.** Run: capture → resize → inference → track → draw → display in a tight loop and measure end-to-end FPS
- Lower inference resolution early: test 320x320 vs 416x416 vs 640x640 and find the accuracy/speed tradeoff for this specific camera angle
- Process every Nth frame for detection; run tracking on all frames. Tracking is cheap; detection is the bottleneck
- Use ONNX Runtime or OpenVINO export instead of PyTorch `.pt` for 2–4x CPU speedup with no code changes
- Implement frame-drop logic explicitly: if pipeline lag exceeds 1 frame, skip rather than queue

**Warning signs:**
- Visualization lags visibly behind real-time action
- Frame timestamps in logs show increasing drift from wall clock
- CPU utilization hits 100% during demo

**Phase:** This must be addressed in the earliest integration milestone. Do not build the REST API or dashboard before verifying real-time throughput on target hardware.

---

### Pitfall 4: Fine-Tuning Dataset Does Not Match Deployment Camera Angle

**What goes wrong:** The public pedestrian detection dataset used for fine-tuning contains front-facing street-level pedestrian images. The deployment camera is overhead (top-down or near-top-down). The model learns to detect upright full-body silhouettes and fails on the overhead view where only head/shoulder blobs are visible.

**Why it happens:** Standard pedestrian datasets (COCO person class, MOT17, CrowdHuman) are predominantly street-level and horizontal-angle footage. Overhead footage is underrepresented.

**Consequences:** Detection recall drops severely in production. The tracker sees intermittent detections and spawns many short tracks, causing systematic undercounting. This is only discovered after deployment.

**Prevention:**
- Before fine-tuning, audit the public dataset: what percentage of images are overhead or near-overhead? If below ~20%, the model needs overhead-specific data
- Source or generate overhead pedestrian data: PETS2009 (top-down scenarios), UCF-QNRF (mixed angles), or synthetically via camera angle augmentation
- During fine-tuning, apply aggressive augmentation: perspective transforms, random rotations, scale variation to simulate different heights and angles
- At minimum, collect a small set (50–100 images) from the actual deployment camera and include them in fine-tuning validation to measure real-world recall
- Test the base model on a few frames from the actual camera before committing to the fine-tuning plan

**Warning signs:**
- mAP on public benchmark looks good, but visual demo on camera feed shows many missed detections
- Bounding boxes are consistently wrong shape (landscape instead of portrait, or missing upper-body-only people)
- Model detects people reliably when standing in full-body view but misses them approaching

**Phase:** Data pipeline and fine-tuning phases. The camera angle question must be resolved before dataset collection begins.

---

### Pitfall 5: "Inside Count" State Is Not Persisted — Loses Count on Restart

**What goes wrong:** The current occupancy (people inside) is held only in memory. When the service restarts (crash, deploy, reboot), the count resets to zero. The dashboard shows 0 people inside even if 50 people are actually present. This makes the system unreliable for operational decisions.

**Why it happens:** It seems simpler to just keep counters in RAM. Persistence feels like "extra infrastructure."

**Consequences:** Any unplanned restart silently corrupts the occupancy metric. Users lose trust. The dashboard becomes misleading rather than informative.

**Prevention:**
- Persist entry/exit events to a log file or SQLite database as they occur (event sourcing pattern) — current count is derived by replaying the log, not stored directly
- The persisted format should be an append-only event log: `{timestamp, direction, track_id}` — this also enables historical analytics
- At startup, compute current count from the log for the current operational day (or since last manual reset)
- Include an explicit "reset" API endpoint for facility managers to zero the count when all people have left

**Warning signs:**
- No database or log file in the project plan for counting events
- Count state only lives in a Python variable

**Phase:** API and persistence design phase. Establish the event log schema before implementing the REST API endpoint.

---

## Moderate Pitfalls

---

### Pitfall 6: Tracker Generates Ghost Tracks for Stationary Objects

**What goes wrong:** People who pause in the doorway, stand still near the entrance (checking phone, waiting), or leave a bag near the door generate "stationary tracks." These tracks may cross the counting line when the person eventually moves — but the person was there the whole time and should only be counted once.

**Prevention:**
- Implement a velocity filter: tracks with near-zero displacement over N frames are flagged as "stationary" and excluded from crossing triggers
- In the visualization, mark stationary tracks visually (different color) so they are easy to spot during debugging
- Consider that people who stand still and then back up (without entering) should also not be counted — velocity filter handles this naturally

**Warning signs:** Count incrementing when the video shows someone standing still near the line.

**Phase:** Tracking and counting logic.

---

### Pitfall 7: Counting Accuracy Metric Defined Too Late

**What goes wrong:** The system is built without a ground truth dataset or evaluation protocol. Developers assess accuracy by "it looks right visually." Accuracy is never quantitatively measured until late in the project or after deployment.

**Prevention:**
- Define accuracy metric upfront: count error rate = `|predicted_count - ground_truth_count| / ground_truth_count`
- Record a small set of annotated test videos (with known entry/exit counts) early — even 5–10 minutes of manually verified footage is enough
- Run the evaluation script after every significant change to tracking or counting logic
- Set a target threshold (e.g., <5% error rate) before declaring the system production-ready

**Warning signs:** No `evaluate.py` or test video dataset in the project plan.

**Phase:** Testing and metrics phase, but the ground truth collection must be planned in the data pipeline phase.

---

### Pitfall 8: Bounding Box Centroid Used Instead of Foot Point for Line Crossing

**What goes wrong:** Using the center of the bounding box as the crossing reference point. When two people partially overlap (one behind the other), the merged bounding box centroid may be in the wrong position, triggering a crossing when neither person actually crossed.

**Prevention:**
- Use the **bottom center** of the bounding box (foot position) as the reference point for line crossing. Foot position is more stable and corresponds to actual floor position
- Bottom-center is standard practice in pedestrian tracking (MOT metrics use it for distance calculations)
- This is especially important for the overhead camera where "centroid" and "foot position" may diverge

**Warning signs:** False crossings when people stand near each other close to the line.

**Phase:** Counting logic implementation.

---

### Pitfall 9: No Graceful Handling of Video Stream Interruption

**What goes wrong:** The camera feed drops (network hiccup, camera reboot, cable issue). The application crashes or hangs indefinitely. All accumulated tracker state is lost. When the feed resumes, the system is in an unknown state and starts counting from scratch.

**Prevention:**
- Implement reconnect logic with exponential backoff for `cv2.VideoCapture`
- On reconnect, clear all active tracks (stale track IDs should not persist across stream interruptions)
- Log the interruption event with timestamp — the dashboard can show a "signal lost" indicator
- Do NOT attempt to carry over track IDs across stream interruptions; start fresh tracking state

**Warning signs:** No error handling around the video capture loop in the design.

**Phase:** Core pipeline implementation.

---

## Minor Pitfalls

---

### Pitfall 10: Fine-Tuning Overfits on Small Dataset

**What goes wrong:** Fine-tuning on a small or poorly augmented dataset causes the model to overfit. It performs well on training images but degrades on slight variations (different lighting, slightly different camera position).

**Prevention:**
- Use aggressive augmentation: mosaic, random perspective, HSV shifts, horizontal flip
- Monitor validation loss during fine-tuning — stop when validation loss starts diverging from training loss
- Keep the fine-tuning learning rate low (1e-4 to 1e-3 range) when adapting a pretrained model to avoid destroying pretrained features

**Phase:** Fine-tuning and model training phase.

---

### Pitfall 11: Non-Maximum Suppression Threshold Too Loose

**What goes wrong:** With `iou_threshold` for NMS set too high, overlapping detections of the same person are both kept. Tracker receives two bounding boxes for one person, creates two tracks, both cross the line — person counted twice.

**Prevention:**
- Use NMS IOU threshold of 0.4–0.5 for pedestrian detection (default in YOLOv8 is 0.45 — verify this is appropriate for overhead view where heads appear small)
- Confidence threshold: start at 0.5 and tune; too low floods tracker with false positives, too high misses real people

**Phase:** Detection configuration during integration testing.

---

### Pitfall 12: Dashboard Shows Stale Data Without Indicating Staleness

**What goes wrong:** WebSocket or polling connection between backend and frontend drops. Dashboard continues showing old counts without indicating they are stale. Operations staff make decisions on outdated data.

**Prevention:**
- Include a `last_updated` timestamp on all API responses
- Dashboard must display time-since-last-update and visually indicate when data is older than a threshold (e.g., >5 seconds)
- Implement heartbeat from backend to frontend; frontend shows "disconnected" banner if heartbeat is missed

**Phase:** Dashboard and API implementation.

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|----------------|------------|
| Dataset collection for fine-tuning | Public dataset is wrong camera angle (Pitfall 4) | Audit angle distribution before committing; source overhead data |
| Fine-tuning model | Overfit on small dataset (Pitfall 10); NMS config (Pitfall 11) | Aggressive augmentation, validation monitoring |
| CPU pipeline integration | Throughput not meeting real-time budget (Pitfall 3) | Profile full pipeline on target hardware first; use ONNX export |
| Tracking implementation | ID switching / double counting (Pitfall 1); ghost tracks (Pitfall 6) | Tune max_age, min_hits; add crossing cooldown; velocity filter |
| Counting line logic | Direction logic breaks on oblique paths (Pitfall 2); wrong reference point (Pitfall 8) | Use crossing zone, foot-point centroid, trajectory vector |
| Persistence / API | Count lost on restart (Pitfall 5) | Event log from day one; derive state from log |
| Dashboard implementation | Stale data shown without indication (Pitfall 12) | Heartbeat + timestamp in all responses |
| Accuracy evaluation | No ground truth defined (Pitfall 7) | Record annotated test videos early; define metric before milestone |

---

## Sources

**Confidence note:** Web search tools were unavailable during this research session. Findings are based on established patterns documented in:

- MOT Challenge benchmarks and associated tracker comparison literature (ByteTrack, StrongSORT, BoT-SORT papers) — HIGH confidence for tracking pitfalls
- Ultralytics YOLOv8 documentation and known CPU inference characteristics — MEDIUM confidence (version-specific details may have changed)
- Standard pedestrian dataset coverage analysis (COCO, CrowdHuman, MOT17 angle distributions) — MEDIUM confidence
- General CV system design patterns for entry/exit counting — HIGH confidence (well-established domain)

**Gaps requiring validation:**
- Current CPU inference speed for YOLOv8n at various resolutions on target hardware — must be benchmarked on actual deployment machine
- Whether ByteTrack or StrongSORT performs better for overhead pedestrian view specifically — run comparison experiment early
- ONNX Runtime vs OpenVINO speedup on the specific CPU model available — benchmark before committing to export format

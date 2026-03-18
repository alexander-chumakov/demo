# Feature Landscape

**Domain:** People counting / pedestrian detection via camera feed
**Project:** PeopleCounter
**Researched:** 2026-03-18
**Confidence:** MEDIUM — based on established domain knowledge (training data through Aug 2025); web verification unavailable in this session

---

## Table Stakes

Features users expect from any people counting system. Missing = product feels incomplete or untrustworthy.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Real-time in/out counter | Core value proposition — the count IS the product | Low | Single integer pair: entered / exited |
| Current occupancy (inside = entered - exited) | Derived from counter, universally expected | Low | Requires persistent state across resets |
| Counting line (virtual tripwire) | Standard mechanism for directional counting; every serious system uses this | Medium | Line defined in image coordinates; direction = which side person crosses from |
| Per-person track ID assignment | Required for accurate directional counting; prevents double-counting | Medium | Short-lived IDs, not persistent identity |
| Bounding box visualization on live feed | Operators need to verify the system is working; blind trust is rare | Low | Overlay on MJPEG or WebRTC stream |
| REST API: GET current stats | Downstream integrations (BMS, dashboards) pull via API | Low | Returns `{entered, exited, inside, timestamp}` |
| REST API: GET historical counts | Time-series query for reports and trend analysis | Medium | Requires persistent storage; query by time range |
| Web dashboard — live counter display | Primary UI; operators monitor in browser | Low | WebSocket or SSE for push updates |
| Web dashboard — live video feed | Visual confirmation the camera is working and detection is running | Medium | MJPEG stream or WebSocket frames |
| Session reset / manual correction | Counts drift over time; operators must be able to reset or adjust | Low | POST /reset or dashboard button |
| Configurable counting line position | Camera angle varies per installation; line must be repositionable | Medium | UI to draw line on video frame |
| Detection confidence threshold config | Different environments need tuning; no one-size-fits-all threshold | Low | Config file or dashboard setting |
| FPS / latency indicator | Operators need to know if processing is keeping up with real-time | Low | Exposed in dashboard or API health endpoint |
| System health endpoint | `GET /health` — standard for any networked service | Low | Returns uptime, model loaded, camera connected |

## Differentiators

Features that set the product apart. Not universally expected, but valued — especially for commercial deployments.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Hourly / daily / weekly aggregate charts | Turns raw counts into business intelligence | Medium | Bar/line chart on dashboard; requires time-series DB or bucketing |
| Peak occupancy tracking | Identifies busiest periods; useful for staffing, security, compliance | Low | Derived from existing time-series data |
| Occupancy threshold alerts (webhook or email) | Proactive notification when building is over/under capacity | Medium | Rule engine + notification delivery; useful for fire safety / capacity limits |
| Export counts to CSV | Non-technical stakeholders want spreadsheets | Low | GET /export?from=...&to=... returns CSV |
| Dwell-time / flow-rate metrics | Measures throughput not just headcount; valuable for retail/events | High | Requires per-track timing; significantly more complex than counting |
| Multi-zone / multi-line counting | One camera can cover lobby + elevator bank; multiple virtual lines | High | Complex state management; out of scope for v1 |
| Annotated video recording (events only) | Log entry/exit clips for audit; useful for security use cases | High | Storage-intensive; requires clip extraction logic |
| Configurable counting direction label ("IN" / "OUT") | Cameras mounted at different orientations; labels need to match reality | Low | Config flag, minimal effort, high perceived polish |
| Dark mode dashboard | UX polish; security operators often prefer dark environments | Low | CSS theming |
| Mobile-responsive dashboard | Operators check from phone; no native app but responsive web | Low | CSS responsive layout |
| API authentication (API key) | Required for any multi-tenant or externally-exposed deployment | Medium | Simple Bearer token; middleware addition |
| WebSocket push for real-time counter | Eliminates polling from dashboard; smoother UX | Medium | Socket.IO or native WS; replaces SSE or polling |
| Reconnect / camera-loss recovery | Camera disconnects happen; system should recover automatically without restart | Medium | Connection retry loop with backoff |
| Model hot-swap without restart | Swap to a better fine-tuned model in production without downtime | High | Version management complexity; likely overkill for v1 |

## Anti-Features

Features to deliberately NOT build. Each has a reason and a "what to do instead."

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| Face recognition / person identification | Privacy violation in most jurisdictions (GDPR, CCPA); legally risky; explicitly out of scope | Count by track ID only; never store facial features |
| GPU-only inference path | Hardware constraint: system must run on CPU | Use YOLOv8n or MobileNet-class model; export to ONNX for CPU optimization |
| Multi-camera management UI | Adds significant complexity; one camera per entrance is the stated scope | Design API to be stateless per-stream so multi-camera can be added later without refactor |
| Mobile native app (iOS/Android) | Development cost is high; web dashboard on mobile covers the use case | Responsive web dashboard |
| Per-person re-identification across sessions | Requires biometric-level tracking; privacy risk; overkill for headcount | Flush track IDs on session reset; IDs are ephemeral |
| Age / gender / demographic inference | Privacy risk; out of scope; adds model complexity | Reject if requested; note in API docs that only headcount is provided |
| Full video recording / surveillance DVR | Scope creep into a different product category; storage-heavy | Expose live MJPEG stream only; do not persist video |
| Custom model training UI | Training belongs in the ML pipeline, not the web app | Document fine-tuning as a separate offline workflow |
| Multi-tenant SaaS with billing | Massive scope expansion; this is an on-premise/single-org tool | Single deployment, single API key if auth is needed |
| On-device edge deployment (embedded firmware) | Different product entirely; requires different runtime and packaging | Ship as a Python service; containerize with Docker for portability |

---

## Feature Dependencies

```
Camera feed ingestion
  → Frame capture / decoding
      → Person detection (model inference)
          → Track ID assignment (tracker: SORT/ByteTrack)
              → Counting line crossing detection
                  → In/Out counter update
                      → Current occupancy calculation
                          → REST API (current stats)
                          → WebSocket push to dashboard
                              → Live counter display on dashboard
                          → Time-series storage
                              → Historical API endpoint
                              → Aggregate charts on dashboard
                              → CSV export
                              → Peak occupancy
                              → Occupancy alerts (threshold on occupancy)

Counting line position config → Counting line crossing detection
Detection confidence config   → Person detection
Session reset                 → In/Out counter update (clears state)
Live video visualization      → Frame capture (separate render path, parallel to inference)
```

Key dependency chain: detection quality drives everything downstream. A poor detector means the counter is wrong regardless of how good the tracker or line-crossing logic is.

---

## MVP Recommendation

Prioritize these for the first working version:

1. Person detection with bounding box visualization (verify the model works)
2. Track ID assignment (SORT or ByteTrack — required for direction)
3. Counting line crossing with in/out direction logic
4. Current occupancy calculation (entered - exited)
5. REST API: GET /stats (current) and GET /health
6. Web dashboard: live counter + live video feed
7. Session reset via API and dashboard
8. Configurable counting line position (essential for any real installation)
9. Configurable confidence threshold (required for tuning)

**Defer to post-MVP:**
- Historical time-series storage and charts (adds DB dependency; validate accuracy first)
- Occupancy threshold alerts (requires notification infra)
- CSV export (trivial once time-series exists)
- API authentication (add when first external consumer needs it)
- WebSocket push (polling works fine for MVP; optimize later)
- Camera reconnect / recovery (handle in v2 once baseline works)

**Rationale:** The MVP validates that detection + tracking + counting is accurate. Everything else is presentation and integration. Do not build dashboards before you trust the counter.

---

## Accuracy as a Feature

Unlike typical CRUD software, accuracy is itself a feature in detection systems. The following are feature-level accuracy concerns:

| Concern | Why It Matters | Mitigation |
|---------|---------------|------------|
| Double-counting (same person counted twice) | Track ID solves this — without tracker, detection fires on every frame | Mandatory: tracker must be in pipeline before any count is exposed |
| Missed counts (person not detected) | Low recall means the count is always understated | Model fine-tuning on top-down / entrance-angle data |
| Direction error (exit counted as entry) | Occurs when person moves slowly or hovers near counting line | Hysteresis zone around counting line — require N pixels past line before counting |
| Occlusion errors (two people close together) | Single detection bbox for two people; one count instead of two | Acknowledge as a known limitation; document expected accuracy range |
| Drift over long sessions | Small errors compound; occupancy diverges from reality | Session reset feature + periodic reconciliation recommendation |

---

## Sources

- Domain knowledge: established people counting / video analytics systems (Axis Communications, Hikvision, Seetec, RetailNext product feature sets) — MEDIUM confidence from training data
- Project constraints from `.planning/PROJECT.md`: CPU-only, single camera, PyTorch, fine-tuned model, web dashboard + API
- SORT/ByteTrack tracker capabilities: well-documented in academic literature and Ultralytics YOLO docs — HIGH confidence
- GDPR/CCPA anti-feature rationale: established regulatory requirement — HIGH confidence

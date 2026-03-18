# Requirements: PeopleCounter

**Defined:** 2026-03-18
**Core Value:** Точный подсчёт людей вход/выход в реальном времени

## v1 Requirements

### Detection & Tracking

- [ ] **DET-01**: System processes live camera video feed for person detection in real-time on CPU
- [ ] **DET-02**: System detects people on video frames using fine-tuned YOLO11n model
- [ ] **DET-03**: System assigns persistent track IDs to detected people via ByteTrack
- [ ] **DET-04**: System determines direction of movement through counting line (entry/exit)

### Data & Training

- [ ] **DATA-01**: Pipeline prepares public pedestrian dataset (download, convert, split) for fine-tuning
- [ ] **DATA-02**: Fine-tuned YOLO11n model achieves adequate precision/recall on pedestrian detection

### API & Dashboard

- [ ] **API-01**: REST API endpoint returns current counts (entered/exited/currently inside)
- [ ] **API-02**: Web dashboard displays live statistics updated in real-time
- [ ] **API-03**: Counter state and crossing events persist in SQLite (survives restarts)
- [ ] **API-04**: Dashboard displays historical charts of entries/exits by hour and day

### Monitoring

- [ ] **MON-01**: Video output renders bounding boxes, track IDs, counting line, and counter overlay
- [ ] **MON-02**: Accuracy evaluation compares system count vs manual ground truth on test video
- [ ] **MON-03**: Health check API endpoint reports service status

## v2 Requirements

### Detection & Tracking

- **DET-05**: Configurable counting line position via API/dashboard
- **DET-06**: ONNX/OpenVINO model export for CPU optimization
- **DET-07**: Adaptive frame-skip based on CPU load

### API & Dashboard

- **API-05**: WebSocket push-updates for real-time dashboard
- **API-06**: API authentication (token-based)
- **API-07**: Alerts when occupancy exceeds threshold

### Monitoring

- **MON-04**: Automatic camera reconnect on connection loss

## Out of Scope

| Feature | Reason |
|---------|--------|
| Face recognition / person identification | Privacy/legal risk, not needed for counting |
| GPU inference | No GPU available, CPU-only constraint |
| Multi-camera support | Single camera per instance for v1 |
| Mobile app | Web dashboard only |
| Demographic analysis (age/gender) | Privacy concerns, out of scope |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| DET-01 | Phase 3 | Pending |
| DET-02 | Phase 3 | Pending |
| DET-03 | Phase 3 | Pending |
| DET-04 | Phase 4 | Pending |
| DATA-01 | Phase 2 | Pending |
| DATA-02 | Phase 2 | Pending |
| API-01 | Phase 5 | Pending |
| API-02 | Phase 5 | Pending |
| API-03 | Phase 5 | Pending |
| API-04 | Phase 5 | Pending |
| MON-01 | Phase 4 | Pending |
| MON-02 | Phase 4 | Pending |
| MON-03 | Phase 5 | Pending |

**Coverage:**
- v1 requirements: 13 total
- Mapped to phases: 13
- Unmapped: 0 ✓

---
*Requirements defined: 2026-03-18*
*Last updated: 2026-03-18 after roadmap creation — traceability complete*

# Phase 1: Foundation - Context

**Gathered:** 2026-03-18
**Status:** Ready for planning

<domain>
## Phase Boundary

Project scaffolding, dependencies pinned, YOLO11n baseline inference confirmed on target hardware with FPS benchmark. No pipeline code — just verify the environment works and the model runs at acceptable speed.

</domain>

<decisions>
## Implementation Decisions

### Project Structure
- Flat modules: `src/detector.py`, `src/tracker.py`, `src/counter.py`, `src/api.py`
- Configuration via `config.yaml` (camera URL, counting line position, model path, thresholds)
- Scripts in `scripts/` folder: `scripts/train.py`, `scripts/benchmark.py`
- Data and models in `data/` and `models/` directories (in .gitignore)

### Benchmark Criteria
- Target: 15+ FPS minimum on CPU
- If below 15 FPS on PyTorch: reduce input resolution (try 320x320 instead of 640x640) before considering ONNX
- Target hardware unknown yet — benchmark on current machine, document results
- Benchmark script should test multiple resolutions (320, 416, 640) and report FPS for each

### Dev Environment
- Python 3.11
- Dependencies: pip + requirements.txt
- Linting: ruff + black
- Dockerfile for deployment (development runs locally with venv)
- Remote repository: https://github.com/alexander-chumakov/demo.git

### Test Strategy
- pytest as test framework
- Smoke test: YOLO11n loads and runs inference on a test image without errors
- Tests in `tests/` directory

### Claude's Discretion
- Exact requirements.txt pinning strategy
- Dockerfile base image choice
- ruff/black configuration details
- Test fixtures and conftest.py structure

</decisions>

<specifics>
## Specific Ideas

No specific requirements — open to standard approaches for ML project scaffolding.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-foundation*
*Context gathered: 2026-03-18*

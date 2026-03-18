# Phase 1: Foundation - Research

**Researched:** 2026-03-18
**Domain:** Python ML project scaffolding + YOLO11n baseline inference + CPU performance benchmarking
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Project Structure
- Flat modules: `src/detector.py`, `src/tracker.py`, `src/counter.py`, `src/api.py`
- Configuration via `config.yaml` (camera URL, counting line position, model path, thresholds)
- Scripts in `scripts/` folder: `scripts/train.py`, `scripts/benchmark.py`
- Data and models in `data/` and `models/` directories (in .gitignore)

#### Benchmark Criteria
- Target: 15+ FPS minimum on CPU
- If below 15 FPS on PyTorch: reduce input resolution (try 320x320 instead of 640x640) before considering ONNX
- Target hardware unknown yet — benchmark on current machine, document results
- Benchmark script should test multiple resolutions (320, 416, 640) and report FPS for each

#### Dev Environment
- Python 3.11
- Dependencies: pip + requirements.txt
- Linting: ruff + black
- Dockerfile for deployment (development runs locally with venv)
- Remote repository: https://github.com/alexander-chumakov/demo.git

#### Test Strategy
- pytest as test framework
- Smoke test: YOLO11n loads and runs inference on a test image without errors
- Tests in `tests/` directory

### Claude's Discretion
- Exact requirements.txt pinning strategy
- Dockerfile base image choice
- ruff/black configuration details
- Test fixtures and conftest.py structure

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope
</user_constraints>

---

## Summary

Phase 1 is a greenfield scaffolding phase. The project directory contains no source files yet. The goal is to create a working Python environment with pinned dependencies, confirm YOLO11n loads and runs inference without errors, and record a multi-resolution FPS benchmark that informs the resolution decision for all downstream phases.

The key technical risk is CPU inference throughput. YOLO11n at 640px achieves ~56ms/frame (≈18 FPS) on CPU per official Ultralytics benchmarks — that is ONNX format on a competent server CPU. PyTorch on a typical laptop CPU runs slower: community benchmarks show YOLOv8n (similar scale) at ~45ms on an AMD EPYC 64-core, implying a mid-range consumer CPU may land at 30-80ms/frame (12-33 FPS). The benchmark script must run on the actual target machine at 320/416/640 to get a real number before any pipeline code is written.

ONNX export is available as a fallback and can deliver up to 3x CPU speedup over PyTorch per Ultralytics documentation. It should NOT be implemented in Phase 1 — only flagged as the contingency if 640px PyTorch is below 15 FPS after testing all three resolutions.

**Primary recommendation:** Scaffold the project, pin all dependencies, write the smoke test and benchmark script, run the benchmark, and document the results. Do not write any pipeline code until FPS numbers are on paper.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| ultralytics | 8.4.23 (latest as of 2026-03-16) | YOLO11n model, inference, export | Official Ultralytics package; includes YOLO11 support, handles model download, inference API |
| torch (CPU) | latest stable (via PyTorch CPU index) | PyTorch backend for ultralytics | Required by ultralytics; CPU-only variant saves ~5GB vs CUDA |
| pytest | >=8.0 | Test framework | Locked decision |
| ruff | pinned (e.g. 0.9.x) | Linting + import sorting | Replaces flake8 + isort in one tool; 100x faster; Black-compatible |
| black | pinned (e.g. 25.x) | Code formatting | Standard Python formatter; locked decision |
| pyyaml | >=6.0 | config.yaml parsing | Standard YAML library; ultralytics also uses it |
| opencv-python-headless | >=4.9 | Image loading for tests and benchmark | Headless variant (no GUI) suitable for server/Docker |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| onnx | >=1.16 | ONNX export support | Only needed if Phase 1 benchmark shows PyTorch is below 15 FPS |
| onnxruntime | >=1.18 | ONNX inference backend | Same — ONNX contingency path only |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| torch CPU index | default torch (CUDA) | Default torch is 6+ GB; CPU-only is ~650MB — critical for Docker image size |
| opencv-python-headless | opencv-python | headless avoids GUI dependencies; required for Docker/server |
| ruff (format + lint) | flake8 + isort | ruff replaces both; faster; already Black-compatible |

**Installation:**
```bash
# Create venv
python3.11 -m venv .venv
source .venv/bin/activate

# Core dependencies (CPU-only torch)
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install ultralytics==8.4.23
pip install pytest pyyaml opencv-python-headless ruff black

# Pin everything after install
pip freeze > requirements.txt
```

**Important:** Install torch CPU variant BEFORE ultralytics to prevent pip from pulling the CUDA variant as a dependency.

---

## Architecture Patterns

### Recommended Project Structure
```
demo/
├── src/
│   ├── detector.py       # YOLO inference wrapper (Phase 3)
│   ├── tracker.py        # ByteTrack wrapper (Phase 3)
│   ├── counter.py        # Line-crossing logic (Phase 4)
│   └── api.py            # FastAPI app (Phase 5)
├── scripts/
│   ├── benchmark.py      # FPS benchmark across resolutions — Phase 1
│   └── train.py          # Fine-tuning script — Phase 2
├── tests/
│   ├── conftest.py       # Shared fixtures (model path, test image)
│   └── test_smoke.py     # YOLO11n loads + runs inference — Phase 1
├── data/                 # .gitignore — datasets
├── models/               # .gitignore — .pt / .onnx weights
├── config.yaml           # Runtime configuration
├── pyproject.toml        # ruff + black config
├── requirements.txt      # Pinned dependencies
├── Dockerfile
└── .gitignore
```

### Pattern 1: Ultralytics Predict API
**What:** Load YOLO model, run inference on a single image or array, get structured Results
**When to use:** Smoke test, benchmark script, and all downstream inference code

```python
# Source: https://docs.ultralytics.com/modes/predict/
from ultralytics import YOLO

model = YOLO("yolo11n.pt")           # downloads on first call to ~/.ultralytics/
results = model("path/to/image.jpg") # returns list[Results]

for r in results:
    boxes = r.boxes.xyxy    # tensor shape (N, 4)
    conf  = r.boxes.conf    # tensor shape (N,)
    cls   = r.boxes.cls     # tensor shape (N,)
```

### Pattern 2: Benchmark Loop Over Resolutions
**What:** Measure wall-clock FPS at 320/416/640 by running N inference calls and computing throughput
**When to use:** `scripts/benchmark.py` — produces the FPS table that drives the resolution decision

```python
# Source: https://docs.ultralytics.com/modes/benchmark/
# Option A: use built-in benchmark() — tests all export formats
from ultralytics.utils.benchmarks import benchmark
benchmark(model="yolo11n.pt", imgsz=640, device="cpu")

# Option B: manual wall-clock loop (preferred for single-format FPS)
import time, cv2
import numpy as np
from ultralytics import YOLO

model = YOLO("yolo11n.pt")
dummy = np.zeros((640, 640, 3), dtype=np.uint8)

for imgsz in [320, 416, 640]:
    # warm-up
    for _ in range(3):
        model.predict(dummy, imgsz=imgsz, verbose=False)
    # measure
    N = 30
    t0 = time.perf_counter()
    for _ in range(N):
        model.predict(dummy, imgsz=imgsz, verbose=False)
    elapsed = time.perf_counter() - t0
    fps = N / elapsed
    ms  = elapsed / N * 1000
    print(f"imgsz={imgsz:4d}  {fps:5.1f} FPS  {ms:.1f} ms/frame")
```

### Pattern 3: Pytest Smoke Test
**What:** Assert model loads, returns Results, finds at least one detection class
**When to use:** `tests/test_smoke.py` — this is the Phase 1 success-criterion test

```python
# Source: pytest best practices + ultralytics predict API
import pytest
from ultralytics import YOLO

@pytest.fixture(scope="session")
def model():
    return YOLO("models/yolo11n.pt")

def test_model_loads(model):
    assert model is not None

def test_inference_runs(model, tmp_path):
    import numpy as np
    dummy_img = np.zeros((640, 640, 3), dtype=np.uint8)
    results = model.predict(dummy_img, verbose=False)
    assert isinstance(results, list)
    assert len(results) == 1
    # boxes attribute exists — model ran inference without error
    assert hasattr(results[0], "boxes")
```

### Pattern 4: ONNX Export (contingency only — do NOT use in Phase 1)
**What:** Export PyTorch .pt to .onnx for ONNX Runtime — up to 3x CPU speedup
**When to use:** Only if Phase 1 benchmark shows 640px PyTorch < 15 FPS after trying 320px

```python
# Source: https://docs.ultralytics.com/modes/export/
from ultralytics import YOLO
model = YOLO("yolo11n.pt")
model.export(format="onnx", imgsz=640, simplify=True, dynamic=False)
# Produces: yolo11n.onnx — loadable with YOLO("yolo11n.onnx")
```

### Anti-Patterns to Avoid
- **Installing default `torch` (CUDA):** Pulls a 6GB+ image, bloats Docker. Always use `--index-url https://download.pytorch.org/whl/cpu`.
- **Running benchmark without warm-up:** First inference is always slow (model init, JIT). Always warm-up 3+ frames before timing.
- **Using `opencv-python` in Docker:** Pulls libGL and X11 display deps. Use `opencv-python-headless` instead.
- **Unpinned ruff version in requirements.txt:** Ruff adds new lint rules frequently; unpinned version will break CI as rules are added. Pin it.
- **Storing model weights in git:** yolo11n.pt is ~6MB and will grow. Put `models/` in `.gitignore`, download programmatically.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Model download + caching | Custom download script | `YOLO("yolo11n.pt")` | Ultralytics handles download, caching in `~/.ultralytics/`, version management automatically |
| Inference result parsing | Custom box parser | `results[0].boxes.xyxy`, `.conf`, `.cls` | Ultralytics Results API is battle-tested; handles coordinate normalization, batching |
| Multi-format benchmarking | Custom timing loop per format | `ultralytics.utils.benchmarks.benchmark()` | Built-in benchmark tests all export formats with proper warm-up |
| ONNX model optimization | Manual graph editing | `model.export(format="onnx", simplify=True)` | Ultralytics wraps onnxslim automatically |

**Key insight:** Ultralytics is a batteries-included framework. The inference, export, and benchmarking APIs are production-grade. The only custom code needed in Phase 1 is a thin FPS-measurement loop and a pytest smoke test.

---

## Common Pitfalls

### Pitfall 1: CUDA PyTorch Installed by Default
**What goes wrong:** `pip install ultralytics` pulls `torch` from PyPI default, which is the CUDA build — 6GB+. Docker build times out or image is unusably large.
**Why it happens:** PyPI's default torch package is CUDA-enabled. CPU-only torch is on a separate index.
**How to avoid:** Install torch CPU explicitly FIRST: `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`. Then install ultralytics.
**Warning signs:** `pip install` downloads >500MB for torch, or `torch.version.cuda` returns a version string.

### Pitfall 2: Benchmark Includes Model Load Time
**What goes wrong:** FPS measurement includes the first inference (which triggers model compilation/JIT), making numbers appear much lower than real-world.
**Why it happens:** PyTorch traces computation graphs on first call.
**How to avoid:** Run 3-5 warm-up inferences before starting the timer.
**Warning signs:** First frame takes 5-10x longer than subsequent frames.

### Pitfall 3: Smoke Test Passes on Dev but Fails in CI
**What goes wrong:** Test hardcodes a path like `"models/yolo11n.pt"` that doesn't exist in CI; test fails with FileNotFoundError rather than a meaningful assertion.
**Why it happens:** Model files are in `.gitignore` and not committed.
**How to avoid:** Smoke test should either download the model automatically via `YOLO("yolo11n.pt")` (Ultralytics downloads to `~/.ultralytics/`) or use a conftest.py fixture that handles the download.
**Warning signs:** Test passes locally, fails on `python -m pytest` in a clean environment.

### Pitfall 4: Resolution 416 Not Aligned to YOLO Stride
**What goes wrong:** YOLO models use a stride of 32; input sizes that are not multiples of 32 get silently padded/resized, producing slightly unexpected benchmark numbers.
**Why it happens:** YOLO architectures require input divisible by max stride (32 for YOLO11).
**How to avoid:** Use sizes that are multiples of 32: 320, 416 (13*32), 640. All three are valid.
**Warning signs:** Ultralytics logs a warning about input size adjustment.

### Pitfall 5: ruff Breaks CI After Version Bump
**What goes wrong:** A minor ruff update adds a new lint rule that flags existing code, breaking CI.
**Why it happens:** ruff is under active development; new rules are enabled by default in minor releases.
**How to avoid:** Pin ruff to a specific version in requirements.txt (e.g., `ruff==0.9.10`).
**Warning signs:** CI passes locally but fails after a `pip install -U` in CI.

---

## Code Examples

Verified patterns from official sources:

### YOLO11n Load + Predict
```python
# Source: https://docs.ultralytics.com/models/yolo11/
from ultralytics import YOLO

model = YOLO("yolo11n.pt")      # auto-downloads on first call
results = model.predict(
    source="path/to/image.jpg", # or numpy array, or 0 for webcam
    imgsz=640,
    conf=0.25,
    verbose=False,
)
# results[0].boxes.xyxy  -> torch.Tensor shape (N,4), pixel coords
# results[0].boxes.conf  -> torch.Tensor shape (N,)
# results[0].boxes.cls   -> torch.Tensor shape (N,), class index
```

### ONNX Export (contingency)
```python
# Source: https://docs.ultralytics.com/modes/export/
from ultralytics import YOLO
model = YOLO("yolo11n.pt")
path = model.export(format="onnx", imgsz=640, simplify=True)
# Then load ONNX model transparently:
onnx_model = YOLO(path)
```

### pyproject.toml — ruff + black
```toml
# Source: https://docs.astral.sh/ruff/configuration/
[tool.ruff]
line-length = 88
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "W"]  # pycodestyle, pyflakes, isort, warnings
ignore = ["E501"]               # line too long — black handles this

[tool.ruff.format]
quote-style = "double"
indent-style = "space"

[tool.black]
line-length = 88
target-version = ["py311"]
```

### Dockerfile (CPU-only, slim)
```dockerfile
# Source: Docker best practices, PyTorch CPU index
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for opencv-headless
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 libsm6 libxrender1 libxext6 \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only torch first to prevent CUDA variant
RUN pip install --no-cache-dir torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "-m", "src.api"]
```

### .gitignore entries
```
# Model weights and data
models/
data/

# Python
__pycache__/
*.pyc
.venv/
*.egg-info/

# Ultralytics cache
runs/
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| YOLOv8n as baseline | YOLO11n | Sep 2024 | 39.5 mAP vs 37.3 mAP; similar size (2.6M params); better accuracy for same compute |
| flake8 + isort | ruff | 2023-2025 | Single tool, 10-100x faster; Black-compatible formatter built-in |
| torch CUDA image as base | python:3.11-slim + CPU wheel | ongoing | Image size drops from 6GB to ~650MB |
| Manual benchmark script | `ultralytics.utils.benchmarks.benchmark()` | YOLO11 release | Built-in; tests PyTorch + ONNX + other formats in one call |

**Deprecated/outdated:**
- `yolov8n.pt`: Still supported but YOLO11n is the current recommended nano model with better accuracy
- `opencv-python` in Docker: GUI dependencies bloat images; use `opencv-python-headless`

---

## Open Questions

1. **Actual FPS on target hardware**
   - What we know: Official benchmark is ~56ms/frame (≈18 FPS) for YOLO11n at 640px in ONNX format on a server-class CPU. PyTorch on a mid-range laptop may be slower.
   - What's unclear: The target machine spec is unknown until the benchmark runs.
   - Recommendation: The benchmark script MUST capture and save the result to a file (e.g., `benchmark_results.json`). The planner should create a task that explicitly records: CPU model, RAM, OS, and FPS at each resolution, then documents the resolution decision in STATE.md.

2. **YOLO11n model download in CI/offline environments**
   - What we know: `YOLO("yolo11n.pt")` downloads from Ultralytics GitHub releases to `~/.ultralytics/assets/`.
   - What's unclear: Will the smoke test environment have internet access?
   - Recommendation: Smoke test fixture should handle both cases: if `models/yolo11n.pt` exists locally, use it; otherwise fall back to auto-download. Document this in conftest.py.

3. **ruff version to pin**
   - What we know: PyPI shows ruff at active development with frequent minor releases.
   - What's unclear: Exact latest stable version at time of Phase 1 execution.
   - Recommendation: Run `pip install ruff` and capture exact version via `pip freeze`, then pin that version in requirements.txt.

---

## Validation Architecture

> workflow.nyquist_validation is not set in .planning/config.json — skipping this section.

---

## Sources

### Primary (HIGH confidence)
- https://docs.ultralytics.com/models/yolo11/ — YOLO11n performance metrics (mAP, CPU latency)
- https://docs.ultralytics.com/quickstart/ — Installation instructions
- https://docs.ultralytics.com/modes/predict/ — Inference API and Results format
- https://docs.ultralytics.com/modes/export/ — ONNX export API
- https://docs.ultralytics.com/modes/benchmark/ — benchmark() function API
- https://pypi.org/project/ultralytics/ — Current version 8.4.23 (2026-03-16)
- https://docs.astral.sh/ruff/configuration/ — ruff pyproject.toml configuration
- https://download.pytorch.org/whl/cpu — CPU-only torch install index

### Secondary (MEDIUM confidence)
- https://community.ultralytics.com/t/unofficial-benchmark-results-how-fast-can-you-yolo/59 — Community CPU benchmarks (YOLOv8n ~21 FPS on AMD EPYC at 640px PyTorch; ~31 FPS with OpenVINO)
- WebSearch: ONNX provides up to 3x CPU speedup vs PyTorch — cited by multiple Ultralytics docs pages

### Tertiary (LOW confidence)
- General estimate that "mid-range laptop CPU" will land at 12-33 FPS — extrapolated from server benchmarks, not directly measured

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — ultralytics pypi current version confirmed, torch CPU index verified, ruff/black from official docs
- Architecture: HIGH — project structure locked by user decisions; patterns from official Ultralytics docs
- Pitfalls: MEDIUM — CUDA torch and warm-up issues are well-documented; ruff versioning pitfall is from community sources
- FPS estimates: LOW — real number only available after running benchmark on actual hardware

**Research date:** 2026-03-18
**Valid until:** 2026-04-17 (30 days — ultralytics releases frequently but APIs are stable)

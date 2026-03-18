"""
FPS benchmark for YOLO11n at multiple input resolutions.

Usage:
    python scripts/benchmark.py [--model models/yolo11n.pt] [--runs 30] [--warmup 5]

Output:
    Prints FPS table to stdout.
    Saves results to benchmark_results.json in project root.
"""

import argparse
import json
import os
import platform
import time
from datetime import datetime

import numpy as np
import torch
from ultralytics import YOLO

RESOLUTIONS = [320, 416, 640]
DEFAULT_RUNS = 30
DEFAULT_WARMUP = 5
DEFAULT_MODEL = "models/yolo11n.pt"
AUTO_MODEL = "yolo11n.pt"
RESULTS_FILE = "benchmark_results.json"
TARGET_FPS = 15.0


def get_system_info() -> dict:
    """Capture CPU and system information for reproducibility."""
    return {
        "platform": platform.platform(),
        "processor": platform.processor(),
        "python_version": platform.python_version(),
        "torch_version": torch.__version__,
        "cpu_count": os.cpu_count(),
    }


def benchmark_resolution(model: YOLO, imgsz: int, n_runs: int, n_warmup: int) -> dict:
    """Run timed inference loop at a given resolution.

    Args:
        model: Loaded YOLO model.
        imgsz: Input image size (square).
        n_runs: Number of timed inference calls.
        n_warmup: Number of warm-up calls before timing (not counted).

    Returns:
        Dict with fps, ms_per_frame, imgsz.
    """
    dummy = np.zeros((imgsz, imgsz, 3), dtype=np.uint8)

    # Warm-up: PyTorch traces computation graph on first calls — must exclude from timing
    for _ in range(n_warmup):
        model.predict(dummy, imgsz=imgsz, verbose=False)

    # Timed measurement
    t0 = time.perf_counter()
    for _ in range(n_runs):
        model.predict(dummy, imgsz=imgsz, verbose=False)
    elapsed = time.perf_counter() - t0

    fps = n_runs / elapsed
    ms_per_frame = elapsed / n_runs * 1000

    return {
        "imgsz": imgsz,
        "fps": round(fps, 2),
        "ms_per_frame": round(ms_per_frame, 2),
        "n_runs": n_runs,
        "n_warmup": n_warmup,
        "meets_target": fps >= TARGET_FPS,
    }


def main():
    parser = argparse.ArgumentParser(description="YOLO11n CPU FPS benchmark")
    parser.add_argument("--model", default=None, help="Path to .pt model file")
    parser.add_argument(
        "--runs",
        type=int,
        default=DEFAULT_RUNS,
        help="Timed inference runs per resolution",
    )
    parser.add_argument(
        "--warmup", type=int, default=DEFAULT_WARMUP, help="Warm-up runs before timing"
    )
    args = parser.parse_args()

    # Resolve model path: explicit arg > local file > auto-download
    if args.model:
        model_path = args.model
    elif os.path.exists(DEFAULT_MODEL):
        model_path = DEFAULT_MODEL
    else:
        model_path = AUTO_MODEL  # Ultralytics downloads automatically

    print(f"Loading model: {model_path}")
    model = YOLO(model_path)

    system_info = get_system_info()
    print(f"\nSystem: {system_info['platform']}")
    print(f"CPU: {system_info['processor']} ({system_info['cpu_count']} cores)")
    print(f"Torch: {system_info['torch_version']}")
    print(f"\nTarget: {TARGET_FPS}+ FPS\n")
    print(f"{'imgsz':>8}  {'FPS':>8}  {'ms/frame':>10}  {'Meets target':>14}")
    print("-" * 50)

    results = []
    for imgsz in RESOLUTIONS:
        r = benchmark_resolution(model, imgsz, args.runs, args.warmup)
        results.append(r)
        status = "YES" if r["meets_target"] else "NO"
        print(
            f"{r['imgsz']:>8}  {r['fps']:>8.1f}  {r['ms_per_frame']:>10.1f}  {status:>14}"
        )

    # Determine recommended resolution
    viable = [r for r in results if r["meets_target"]]
    if viable:
        # Prefer highest resolution that meets target
        recommended = max(viable, key=lambda r: r["imgsz"])
        recommendation = (
            f"Use imgsz={recommended['imgsz']} — "
            f"{recommended['fps']:.1f} FPS meets {TARGET_FPS} FPS target"
        )
        onnx_needed = False
    else:
        recommendation = (
            f"No resolution meets {TARGET_FPS} FPS target on PyTorch. "
            "Consider ONNX export (see Phase 1 contingency in RESEARCH.md)."
        )
        onnx_needed = True

    print(f"\nRecommendation: {recommendation}")
    if onnx_needed:
        print("ACTION REQUIRED: Update STATE.md — ONNX export needed before Phase 3.")

    # Save results
    output = {
        "timestamp": datetime.now().isoformat(),
        "system": system_info,
        "model_path": model_path,
        "target_fps": TARGET_FPS,
        "results": results,
        "recommendation": recommendation,
        "onnx_needed": onnx_needed,
    }
    with open(RESULTS_FILE, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\nResults saved to {RESULTS_FILE}")


if __name__ == "__main__":
    main()

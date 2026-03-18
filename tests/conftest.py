"""Shared pytest fixtures for PeopleCounter tests."""

import os

import pytest
from ultralytics import YOLO

MODEL_LOCAL = "models/yolo11n.pt"
MODEL_AUTO = "yolo11n.pt"  # Ultralytics downloads to ~/.ultralytics/assets/


@pytest.fixture(scope="session")
def model():
    """Load YOLO11n model.

    Tries models/yolo11n.pt first (local, no network needed).
    Falls back to "yolo11n.pt" which Ultralytics auto-downloads.
    This ensures the test works in both offline (local weights) and
    clean (CI, first run) environments.
    """
    path = MODEL_LOCAL if os.path.exists(MODEL_LOCAL) else MODEL_AUTO
    return YOLO(path)

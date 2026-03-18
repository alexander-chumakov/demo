"""Phase 1 smoke tests: YOLO11n loads and runs inference."""

import numpy as np


def test_model_loads(model):
    """YOLO11n model object is created without error."""
    assert model is not None


def test_inference_runs(model):
    """Model runs inference on a dummy image and returns Results with boxes."""
    dummy_img = np.zeros((640, 640, 3), dtype=np.uint8)
    results = model.predict(dummy_img, imgsz=640, verbose=False)

    assert isinstance(results, list), "predict() must return a list"
    assert len(results) == 1, "single image input must return single result"
    assert hasattr(results[0], "boxes"), "Result must have boxes attribute"
    # boxes attribute exists — model ran inference without error
    # (zero-filled image may produce zero detections, that is fine)

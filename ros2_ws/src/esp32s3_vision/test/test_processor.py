"""Unit tests for the pure OpenCV VisionProcessor engine."""

import cv2
import numpy as np
import pytest

from esp32s3_vision.processor import VisionProcessor, VisionResult


def _make_blank_frame(width: int = 320, height: int = 240) -> np.ndarray:
    return np.zeros((height, width, 3), dtype=np.uint8)


def test_static_sequence_reports_no_motion() -> None:
    processor = VisionProcessor(mode='motion', min_contour_area=400)
    static_frame = _make_blank_frame()
    cv2.rectangle(static_frame, (20, 20), (80, 80), (120, 120, 120), -1)

    for _ in range(5):
        result = processor.process(static_frame)
        assert isinstance(result, VisionResult)
        assert result.motion_detected is False
        assert result.num_regions == 0
        assert result.motion_area_ratio == 0.0
        assert result.annotated_frame.shape == static_frame.shape
        assert result.annotated_frame.dtype == np.uint8


def test_moving_object_triggers_motion_detection() -> None:
    processor = VisionProcessor(mode='motion', min_contour_area=400, diff_threshold=20)
    bg_frame = _make_blank_frame()

    # Initialize background with static frames
    for _ in range(3):
        processor.process(bg_frame)

    # Introduce a bright moving rectangle
    moving_frame = bg_frame.copy()
    cv2.rectangle(moving_frame, (100, 80), (180, 160), (255, 255, 255), -1)

    result = processor.process(moving_frame)
    assert result.motion_detected is True
    assert result.num_regions >= 1
    assert result.motion_area_ratio > 0.0
    assert result.annotated_frame.shape == moving_frame.shape
    assert result.annotated_frame.dtype == np.uint8


def test_edges_and_both_modes_preserve_shape_and_dtype() -> None:
    frame = _make_blank_frame()
    cv2.rectangle(frame, (60, 60), (200, 180), (200, 200, 200), -1)

    edges_processor = VisionProcessor(mode='edges')
    edges_result = edges_processor.process(frame)
    assert edges_result.annotated_frame.shape == frame.shape
    assert edges_result.annotated_frame.dtype == np.uint8
    assert edges_result.motion_detected is False

    both_processor = VisionProcessor(mode='both', min_contour_area=400)
    both_processor.process(_make_blank_frame())
    both_result = both_processor.process(frame)
    assert both_result.annotated_frame.shape == frame.shape
    assert both_result.annotated_frame.dtype == np.uint8
    assert both_result.motion_detected is True
    assert both_result.num_regions >= 1


def test_invalid_mode_raises_value_error() -> None:
    with pytest.raises(ValueError, match='Invalid vision mode'):
        VisionProcessor(mode='invalid_mode')

    processor = VisionProcessor(mode='motion')
    with pytest.raises(ValueError, match='Invalid vision mode'):
        processor.set_mode('unknown')


def test_runtime_mode_switch_and_reset_background() -> None:
    processor = VisionProcessor(mode='motion', min_contour_area=400)
    bg_frame = _make_blank_frame()
    processor.process(bg_frame)

    processor.set_mode('edges')
    assert processor.mode == 'edges'
    res_edges = processor.process(bg_frame)
    assert res_edges.motion_detected is False

    processor.set_mode('both')
    assert processor.mode == 'both'

    # Reset background and feed a bright frame as the new baseline:
    # the first frame after reset must initialize the background with no motion.
    processor.reset_background()
    bright_frame = np.full((240, 320, 3), 180, dtype=np.uint8)
    res_reset = processor.process(bright_frame)
    assert res_reset.motion_detected is False
    assert res_reset.num_regions == 0

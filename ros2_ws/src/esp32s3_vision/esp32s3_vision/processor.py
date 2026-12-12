"""Pure OpenCV vision processing engine decoupled from ROS 2."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

VALID_MODES = ('motion', 'edges', 'both')


@dataclass(frozen=True)
class VisionResult:
    """Output produced by processing a single BGR frame."""

    annotated_frame: np.ndarray
    motion_detected: bool
    num_regions: int
    motion_area_ratio: float


def validate_mode(mode: str) -> str:
    """Validate and normalize a vision processing mode."""
    normalized = str(mode).strip().lower()
    if normalized not in VALID_MODES:
        raise ValueError(
            f"Invalid vision mode '{mode}'. Expected one of: {', '.join(VALID_MODES)}."
        )
    return normalized


class VisionProcessor:
    """Applies motion detection and/or Canny edge overlays to BGR frames."""

    def __init__(
        self,
        mode: str = 'motion',
        min_contour_area: int = 800,
        diff_threshold: int = 25,
        bg_alpha: float = 0.05,
        canny_low: int = 60,
        canny_high: int = 150,
    ) -> None:
        self._mode = validate_mode(mode)
        self.min_contour_area = int(min_contour_area)
        self.diff_threshold = int(diff_threshold)
        self.bg_alpha = float(bg_alpha)
        self.canny_low = int(canny_low)
        self.canny_high = int(canny_high)
        self._bg_avg: Optional[np.ndarray] = None

    @property
    def mode(self) -> str:
        """Current processing mode."""
        return self._mode

    def set_mode(self, mode: str) -> None:
        """Switch processing mode at runtime."""
        self._mode = validate_mode(mode)

    def reset_background(self) -> None:
        """Clear the adaptive background model."""
        self._bg_avg = None

    def process(self, frame: np.ndarray) -> VisionResult:
        """Process a BGR uint8 frame according to the active mode."""
        if not isinstance(frame, np.ndarray) or frame.size == 0:
            raise ValueError('Input frame must be a non-empty numpy.ndarray.')
        if frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError(f'Expected 3-channel BGR frame, got shape {frame.shape}.')

        annotated = frame.copy()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (21, 21), 0)

        motion_detected = False
        num_regions = 0
        motion_area_ratio = 0.0

        if self._mode in ('motion', 'both'):
            motion_detected, num_regions, motion_area_ratio = self._detect_motion(
                blurred, annotated
            )

        if self._mode in ('edges', 'both'):
            self._apply_edges_overlay(gray, annotated)

        self._draw_hud(annotated, motion_detected, num_regions)

        return VisionResult(
            annotated_frame=annotated,
            motion_detected=motion_detected,
            num_regions=num_regions,
            motion_area_ratio=motion_area_ratio,
        )

    def _detect_motion(
        self, blurred_gray: np.ndarray, annotated: np.ndarray
    ) -> tuple[bool, int, float]:
        if self._bg_avg is None or self._bg_avg.shape != blurred_gray.shape:
            self._bg_avg = blurred_gray.astype(np.float32)
            return False, 0, 0.0

        bg_uint8 = cv2.convertScaleAbs(self._bg_avg)
        frame_delta = cv2.absdiff(blurred_gray, bg_uint8)
        _, thresh = cv2.threshold(frame_delta, self.diff_threshold, 255, cv2.THRESH_BINARY)
        dilated = cv2.dilate(thresh, None, iterations=2)
        contours, _ = cv2.findContours(
            dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        cv2.accumulateWeighted(blurred_gray, self._bg_avg, self.bg_alpha)

        total_area = 0.0
        num_regions = 0
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < self.min_contour_area:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 255, 0), 2)
            total_area += area
            num_regions += 1

        frame_area = float(blurred_gray.shape[0] * blurred_gray.shape[1])
        ratio = min(1.0, total_area / frame_area) if frame_area > 0 else 0.0
        return num_regions > 0, num_regions, ratio

    def _apply_edges_overlay(self, gray: np.ndarray, annotated: np.ndarray) -> None:
        edges = cv2.Canny(gray, self.canny_low, self.canny_high)
        annotated[edges > 0] = (0, 255, 255)

    def _draw_hud(
        self, annotated: np.ndarray, motion_detected: bool, num_regions: int
    ) -> None:
        if self._mode == 'edges':
            label = 'MODE: edges'
        else:
            status = f'MOTION ({num_regions})' if motion_detected else 'IDLE'
            label = f'MODE: {self._mode} | {status}'

        color = (0, 255, 0) if motion_detected else (255, 255, 255)
        cv2.putText(
            annotated,
            label,
            (10, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 0, 0),
            3,
            cv2.LINE_AA,
        )
        cv2.putText(
            annotated,
            label,
            (10, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            color,
            1,
            cv2.LINE_AA,
        )

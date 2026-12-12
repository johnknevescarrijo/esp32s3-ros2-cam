"""Helper for constructing sensor_msgs/msg/CameraInfo messages."""

from __future__ import annotations

from typing import Optional, Sequence

from builtin_interfaces.msg import Time
from sensor_msgs.msg import CameraInfo


def build_camera_info(
    frame_id: str,
    width: int,
    height: int,
    stamp: Optional[Time] = None,
    k: Optional[Sequence[float]] = None,
    d: Optional[Sequence[float]] = None,
    r: Optional[Sequence[float]] = None,
    p: Optional[Sequence[float]] = None,
    distortion_model: str = 'plumb_bob',
) -> CameraInfo:
    """Build a CameraInfo message with provided calibration or a default pinhole model."""
    if width <= 0 or height <= 0:
        raise ValueError(f'width and height must be positive, got {width}x{height}')

    msg = CameraInfo()
    msg.header.frame_id = frame_id
    if stamp is not None:
        msg.header.stamp = stamp

    msg.width = int(width)
    msg.height = int(height)
    msg.distortion_model = distortion_model

    if k is not None:
        if len(k) != 9:
            raise ValueError(f'Camera matrix K must have 9 elements, got {len(k)}')
        msg.k = [float(v) for v in k]
    else:
        fx = float(max(width, height))
        fy = fx
        cx = width / 2.0
        cy = height / 2.0
        msg.k = [
            fx, 0.0, cx,
            0.0, fy, cy,
            0.0, 0.0, 1.0,
        ]

    if d is not None:
        msg.d = [float(v) for v in d]
    else:
        msg.d = [0.0, 0.0, 0.0, 0.0, 0.0]

    if r is not None:
        if len(r) != 9:
            raise ValueError(f'Rectification matrix R must have 9 elements, got {len(r)}')
        msg.r = [float(v) for v in r]
    else:
        msg.r = [
            1.0, 0.0, 0.0,
            0.0, 1.0, 0.0,
            0.0, 0.0, 1.0,
        ]

    if p is not None:
        if len(p) != 12:
            raise ValueError(f'Projection matrix P must have 12 elements, got {len(p)}')
        msg.p = [float(v) for v in p]
    else:
        fx = msg.k[0]
        fy = msg.k[4]
        cx = msg.k[2]
        cy = msg.k[5]
        msg.p = [
            fx, 0.0, cx, 0.0,
            0.0, fy, cy, 0.0,
            0.0, 0.0, 1.0, 0.0,
        ]

    return msg

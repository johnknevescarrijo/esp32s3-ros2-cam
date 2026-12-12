"""Unit and integration tests for MjpegClient and camera_info_builder."""

from __future__ import annotations

import http.server
import threading
import time
from typing import List

import cv2
import numpy as np
import pytest
from builtin_interfaces.msg import Time

from esp32s3_cam_bridge.camera_info_builder import build_camera_info
from esp32s3_cam_bridge.mjpeg_client import MjpegClient


def _make_jpeg_bytes(width: int, height: int, color_bgr: tuple[int, int, int]) -> bytes:
    """Create a valid JPEG image in memory using OpenCV."""
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = color_bgr
    ok, encoded = cv2.imencode('.jpg', img)
    assert ok, 'cv2.imencode failed to generate JPEG test frame'
    return encoded.tobytes()


class _MjpegTestServer:
    """Context manager wrapping a ThreadingHTTPServer for MJPEG stream tests."""

    def __init__(self, handler_cls: type[http.server.BaseHTTPRequestHandler]) -> None:
        self._server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler_cls)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        host, port = self._server.server_address
        return f'http://{host}:{port}/stream'

    def __enter__(self) -> '_MjpegTestServer':
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


def test_extracts_multiple_jpeg_frames_with_content_length() -> None:
    frames_to_send: List[bytes] = [
        _make_jpeg_bytes(64, 48, (255, 0, 0)),
        _make_jpeg_bytes(64, 48, (0, 255, 0)),
        _make_jpeg_bytes(64, 48, (0, 0, 255)),
    ]

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace;boundary=frame')
            self.end_headers()
            for payload in frames_to_send:
                header = (
                    f'--frame\r\n'
                    f'Content-Type: image/jpeg\r\n'
                    f'Content-Length: {len(payload)}\r\n\r\n'
                ).encode('ascii')
                self.wfile.write(header)
                self.wfile.write(payload)
                self.wfile.write(b'\r\n')
                self.wfile.flush()

        def log_message(self, format: str, *args) -> None:
            return

    stop_event = threading.Event()
    received: List[bytes] = []

    with _MjpegTestServer(Handler) as server:
        client = MjpegClient(
            stream_url=server.url,
            reconnect_interval_sec=0.1,
            request_timeout_sec=2.0,
            stop_event=stop_event,
        )
        for frame in client.iter_frames():
            received.append(frame)
            if len(received) == len(frames_to_send):
                stop_event.set()
                break

    assert len(received) == len(frames_to_send)
    for sent, got in zip(frames_to_send, received):
        assert got == sent
        decoded = cv2.imdecode(np.frombuffer(got, dtype=np.uint8), cv2.IMREAD_COLOR)
        assert decoded is not None
        assert decoded.shape == (48, 64, 3)


def test_extracts_frames_without_content_length_header() -> None:
    frames_to_send: List[bytes] = [
        _make_jpeg_bytes(32, 24, (10, 20, 30)),
        _make_jpeg_bytes(32, 24, (40, 50, 60)),
    ]

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace;boundary=frame')
            self.end_headers()
            for payload in frames_to_send:
                self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\n\r\n')
                self.wfile.write(payload)
                self.wfile.write(b'\r\n')
                self.wfile.flush()

        def log_message(self, format: str, *args) -> None:
            return

    stop_event = threading.Event()
    received: List[bytes] = []

    with _MjpegTestServer(Handler) as server:
        client = MjpegClient(
            stream_url=server.url,
            reconnect_interval_sec=0.1,
            request_timeout_sec=2.0,
            stop_event=stop_event,
        )
        for frame in client.iter_frames():
            received.append(frame)
            if len(received) == len(frames_to_send):
                stop_event.set()
                break

    assert received == frames_to_send


def test_reconnects_after_server_disconnect() -> None:
    first_frame = _make_jpeg_bytes(40, 30, (128, 0, 128))
    second_frame = _make_jpeg_bytes(40, 30, (0, 128, 128))
    request_counter = {'count': 0}
    lock = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            with lock:
                request_counter['count'] += 1
                attempt = request_counter['count']

            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace;boundary=frame')
            self.end_headers()

            payload = first_frame if attempt == 1 else second_frame
            header = (
                f'--frame\r\n'
                f'Content-Type: image/jpeg\r\n'
                f'Content-Length: {len(payload)}\r\n\r\n'
            ).encode('ascii')
            self.wfile.write(header)
            self.wfile.write(payload)
            self.wfile.write(b'\r\n')
            self.wfile.flush()
            # Handler returns immediately, closing the HTTP connection.

        def log_message(self, format: str, *args) -> None:
            return

    stop_event = threading.Event()
    received: List[bytes] = []

    with _MjpegTestServer(Handler) as server:
        client = MjpegClient(
            stream_url=server.url,
            reconnect_interval_sec=0.05,
            request_timeout_sec=2.0,
            stop_event=stop_event,
        )
        for frame in client.iter_frames():
            received.append(frame)
            if len(received) == 2:
                stop_event.set()
                break

    assert request_counter['count'] >= 2
    assert received == [first_frame, second_frame]


def test_clean_shutdown_via_stop_event() -> None:
    stop_event = threading.Event()
    # Use a closed local port so the client enters reconnect wait immediately.
    client = MjpegClient(
        stream_url='http://127.0.0.1:9/stream',
        reconnect_interval_sec=10.0,
        request_timeout_sec=0.2,
        stop_event=stop_event,
    )

    finished = threading.Event()

    def run_client() -> None:
        for _ in client.iter_frames():
            pass
        finished.set()

    thread = threading.Thread(target=run_client, daemon=True)
    thread.start()

    time.sleep(0.15)
    t0 = time.monotonic()
    stop_event.set()
    assert finished.wait(timeout=1.5), 'MjpegClient did not stop promptly on stop_event'
    elapsed = time.monotonic() - t0
    assert elapsed < 1.5


def test_build_camera_info_default_pinhole() -> None:
    stamp = Time(sec=123, nanosec=456)
    info = build_camera_info(
        frame_id='esp32s3_cam_optical_frame',
        width=640,
        height=480,
        stamp=stamp,
    )

    assert info.header.frame_id == 'esp32s3_cam_optical_frame'
    assert info.header.stamp.sec == 123
    assert info.header.stamp.nanosec == 456
    assert info.width == 640
    assert info.height == 480
    assert info.distortion_model == 'plumb_bob'
    assert list(info.d) == [0.0, 0.0, 0.0, 0.0, 0.0]
    assert list(info.k) == pytest.approx([
        640.0, 0.0, 320.0,
        0.0, 640.0, 240.0,
        0.0, 0.0, 1.0,
    ])
    assert list(info.r) == pytest.approx([
        1.0, 0.0, 0.0,
        0.0, 1.0, 0.0,
        0.0, 0.0, 1.0,
    ])
    assert list(info.p) == pytest.approx([
        640.0, 0.0, 320.0, 0.0,
        0.0, 640.0, 240.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
    ])


def test_build_camera_info_custom_and_validation() -> None:
    custom_k = [500.0, 0.0, 310.0, 0.0, 505.0, 235.0, 0.0, 0.0, 1.0]
    custom_d = [0.1, -0.2, 0.0, 0.0, 0.0]
    info = build_camera_info(
        frame_id='cam_link',
        width=640,
        height=480,
        k=custom_k,
        d=custom_d,
    )
    assert list(info.k) == pytest.approx(custom_k)
    assert list(info.d) == pytest.approx(custom_d)

    with pytest.raises(ValueError):
        build_camera_info(frame_id='cam', width=0, height=480)
    with pytest.raises(ValueError):
        build_camera_info(frame_id='cam', width=640, height=480, k=[1.0, 2.0])

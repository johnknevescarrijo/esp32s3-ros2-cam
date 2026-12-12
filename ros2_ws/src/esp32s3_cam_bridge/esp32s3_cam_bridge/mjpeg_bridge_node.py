"""ROS 2 node bridging an ESP32-S3 HTTP MJPEG stream to sensor_msgs topics."""

from __future__ import annotations

import os
import threading
import time
from typing import Optional

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CameraInfo, CompressedImage, Image

from esp32s3_cam_bridge.camera_info_builder import build_camera_info
from esp32s3_cam_bridge.mjpeg_client import MjpegClient

DEFAULT_STREAM_URL = 'http://192.168.1.100:81/stream'


class MjpegBridgeNode(Node):
    """Publishes Image, CompressedImage, and CameraInfo from an HTTP MJPEG stream."""

    def __init__(self) -> None:
        super().__init__('mjpeg_bridge_node')

        env_url = os.environ.get('ESP32_STREAM_URL', DEFAULT_STREAM_URL)
        self.declare_parameter('stream_url', env_url)
        self.declare_parameter('frame_id', 'esp32s3_cam_optical_frame')
        self.declare_parameter('publish_raw', True)
        self.declare_parameter('publish_compressed', True)
        self.declare_parameter('reconnect_interval_sec', 2.0)
        self.declare_parameter('request_timeout_sec', 5.0)
        self.declare_parameter('max_fps', 0.0)
        self.declare_parameter('use_best_effort_qos', False)

        raw_url = str(self.get_parameter('stream_url').value).strip()
        self._stream_url = raw_url if raw_url else env_url
        self._frame_id = str(self.get_parameter('frame_id').value)
        self._publish_raw = bool(self.get_parameter('publish_raw').value)
        self._publish_compressed = bool(self.get_parameter('publish_compressed').value)
        self._reconnect_interval_sec = float(self.get_parameter('reconnect_interval_sec').value)
        self._request_timeout_sec = float(self.get_parameter('request_timeout_sec').value)
        self._max_fps = float(self.get_parameter('max_fps').value)
        self._use_best_effort_qos = bool(self.get_parameter('use_best_effort_qos').value)

        reliability = (
            ReliabilityPolicy.BEST_EFFORT
            if self._use_best_effort_qos
            else ReliabilityPolicy.RELIABLE
        )
        qos = QoSProfile(
            reliability=reliability,
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
        )

        self._bridge = CvBridge()
        self._raw_pub = (
            self.create_publisher(Image, '/camera/image_raw', qos)
            if self._publish_raw
            else None
        )
        self._compressed_pub = (
            self.create_publisher(CompressedImage, '/camera/image_raw/compressed', qos)
            if self._publish_compressed
            else None
        )
        self._info_pub = self.create_publisher(CameraInfo, '/camera/camera_info', qos)

        self._stop_event = threading.Event()
        self._client = MjpegClient(
            stream_url=self._stream_url,
            reconnect_interval_sec=self._reconnect_interval_sec,
            request_timeout_sec=self._request_timeout_sec,
            stop_event=self._stop_event,
            on_connect=self._on_stream_connect,
            on_disconnect=self._on_stream_disconnect,
        )

        self._first_frame_logged = False
        self._last_publish_time = 0.0
        self._last_warn_time = 0.0
        self._frame_count = 0

        self.get_logger().info(
            f'Starting mjpeg_bridge_node: url={self._stream_url}, '
            f'frame_id={self._frame_id}, publish_raw={self._publish_raw}, '
            f'publish_compressed={self._publish_compressed}, '
            f'qos={"BEST_EFFORT" if self._use_best_effort_qos else "RELIABLE"}'
        )

        self._reader_thread = threading.Thread(
            target=self._stream_loop,
            name='mjpeg_reader',
            daemon=True,
        )
        self._reader_thread.start()

    def _on_stream_connect(self, url: str) -> None:
        self.get_logger().info(f'Connected to MJPEG stream: {url}')

    def _on_stream_disconnect(self, url: str, exc: Exception) -> None:
        self.get_logger().warning(
            f'MJPEG stream disconnected ({url}): {exc}. '
            f'Reconnecting in {self._reconnect_interval_sec:.1f}s...'
        )

    def _stream_loop(self) -> None:
        min_period = (1.0 / self._max_fps) if self._max_fps > 0.0 else 0.0

        for jpeg_bytes in self._client.iter_frames():
            if self._stop_event.is_set() or not rclpy.ok():
                break

            try:
                now_mono = time.monotonic()
                if min_period > 0.0 and (now_mono - self._last_publish_time) < min_period:
                    continue

                np_arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
                bgr_frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
                if bgr_frame is None:
                    if now_mono - self._last_warn_time >= 5.0:
                        self.get_logger().warning('Failed to decode JPEG frame; skipping')
                        self._last_warn_time = now_mono
                    continue

                self._last_publish_time = now_mono
                height, width = bgr_frame.shape[:2]
                stamp = self.get_clock().now().to_msg()

                if not self._first_frame_logged:
                    self.get_logger().info(
                        f'Receiving MJPEG frames at {width}x{height} (frame_id={self._frame_id})'
                    )
                    self._first_frame_logged = True

                if self._compressed_pub is not None:
                    comp_msg = CompressedImage()
                    comp_msg.header.stamp = stamp
                    comp_msg.header.frame_id = self._frame_id
                    comp_msg.format = 'jpeg'
                    comp_msg.data = jpeg_bytes
                    self._compressed_pub.publish(comp_msg)

                if self._raw_pub is not None:
                    img_msg = self._bridge.cv2_to_imgmsg(bgr_frame, encoding='bgr8')
                    img_msg.header.stamp = stamp
                    img_msg.header.frame_id = self._frame_id
                    self._raw_pub.publish(img_msg)

                info_msg = build_camera_info(
                    frame_id=self._frame_id,
                    width=width,
                    height=height,
                    stamp=stamp,
                )
                self._info_pub.publish(info_msg)
                self._frame_count += 1
            except Exception as exc:
                now_mono = time.monotonic()
                if now_mono - self._last_warn_time >= 2.0:
                    self.get_logger().error(f'Error processing MJPEG frame: {exc}')
                    self._last_warn_time = now_mono

    def stop(self) -> None:
        """Stop the MJPEG reader thread cleanly."""
        self._stop_event.set()
        if self._reader_thread.is_alive():
            self._reader_thread.join(timeout=2.0)


def main(args: Optional[list[str]] = None) -> None:
    rclpy.init(args=args)
    node = MjpegBridgeNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.stop()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

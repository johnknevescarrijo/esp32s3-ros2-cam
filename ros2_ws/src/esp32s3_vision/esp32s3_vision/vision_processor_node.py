"""ROS 2 node applying OpenCV vision processing to camera Image topics."""

from __future__ import annotations

from typing import List

import rclpy
from cv_bridge import CvBridge, CvBridgeError
from rcl_interfaces.msg import SetParametersResult
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image
from std_msgs.msg import Bool

from esp32s3_vision.processor import VisionProcessor, validate_mode


class VisionProcessorNode(Node):
    """Subscribes to raw camera frames and publishes annotated frames + motion status."""

    def __init__(self) -> None:
        super().__init__('vision_processor_node')

        self.declare_parameter('input_topic', '/camera/image_raw')
        self.declare_parameter('output_topic', '/camera/vision/image_raw')
        self.declare_parameter('motion_topic', '/camera/vision/motion_detected')
        self.declare_parameter('mode', 'motion')
        self.declare_parameter('min_contour_area', 800)
        self.declare_parameter('diff_threshold', 25)
        self.declare_parameter('bg_alpha', 0.05)
        self.declare_parameter('canny_low', 60)
        self.declare_parameter('canny_high', 150)
        self.declare_parameter('use_best_effort_qos', False)

        input_topic = str(self.get_parameter('input_topic').value)
        output_topic = str(self.get_parameter('output_topic').value)
        motion_topic = str(self.get_parameter('motion_topic').value)
        mode = str(self.get_parameter('mode').value)
        min_contour_area = int(self.get_parameter('min_contour_area').value)
        diff_threshold = int(self.get_parameter('diff_threshold').value)
        bg_alpha = float(self.get_parameter('bg_alpha').value)
        canny_low = int(self.get_parameter('canny_low').value)
        canny_high = int(self.get_parameter('canny_high').value)
        use_best_effort = bool(self.get_parameter('use_best_effort_qos').value)

        self._processor = VisionProcessor(
            mode=mode,
            min_contour_area=min_contour_area,
            diff_threshold=diff_threshold,
            bg_alpha=bg_alpha,
            canny_low=canny_low,
            canny_high=canny_high,
        )
        self._bridge = CvBridge()

        qos = QoSProfile(
            reliability=(
                ReliabilityPolicy.BEST_EFFORT
                if use_best_effort
                else ReliabilityPolicy.RELIABLE
            ),
            history=HistoryPolicy.KEEP_LAST,
            depth=5,
        )

        self._image_pub = self.create_publisher(Image, output_topic, qos)
        self._motion_pub = self.create_publisher(Bool, motion_topic, qos)
        self._image_sub = self.create_subscription(
            Image, input_topic, self._on_image, qos
        )

        self.add_on_set_parameters_callback(self._on_parameters_set)

        self.get_logger().info(
            f'VisionProcessorNode started (mode={self._processor.mode}, '
            f'in={input_topic}, out={output_topic}, motion={motion_topic})'
        )

    def _on_parameters_set(self, params: List[Parameter]) -> SetParametersResult:
        for param in params:
            name = param.name
            value = param.value
            if name == 'mode':
                try:
                    new_mode = validate_mode(str(value))
                except ValueError as exc:
                    return SetParametersResult(successful=False, reason=str(exc))
                self._processor.set_mode(new_mode)
                self.get_logger().info(f'Updated vision mode to: {new_mode}')
            elif name == 'min_contour_area':
                if int(value) < 0:
                    return SetParametersResult(
                        successful=False, reason='min_contour_area must be >= 0'
                    )
                self._processor.min_contour_area = int(value)
            elif name == 'diff_threshold':
                if not (0 <= int(value) <= 255):
                    return SetParametersResult(
                        successful=False, reason='diff_threshold must be in [0, 255]'
                    )
                self._processor.diff_threshold = int(value)
            elif name == 'bg_alpha':
                if not (0.0 < float(value) <= 1.0):
                    return SetParametersResult(
                        successful=False, reason='bg_alpha must be in (0.0, 1.0]'
                    )
                self._processor.bg_alpha = float(value)
            elif name == 'canny_low':
                if int(value) < 0:
                    return SetParametersResult(
                        successful=False, reason='canny_low must be >= 0'
                    )
                self._processor.canny_low = int(value)
            elif name == 'canny_high':
                if int(value) < 0:
                    return SetParametersResult(
                        successful=False, reason='canny_high must be >= 0'
                    )
                self._processor.canny_high = int(value)

        return SetParametersResult(successful=True)

    def _on_image(self, msg: Image) -> None:
        try:
            frame = self._bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except CvBridgeError as exc:
            self.get_logger().warning(f'Failed to convert incoming image: {exc}')
            return

        result = self._processor.process(frame)

        out_msg = self._bridge.cv2_to_imgmsg(result.annotated_frame, encoding='bgr8')
        out_msg.header.stamp = msg.header.stamp
        out_msg.header.frame_id = msg.header.frame_id
        self._image_pub.publish(out_msg)

        motion_msg = Bool()
        motion_msg.data = result.motion_detected
        self._motion_pub.publish(motion_msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = VisionProcessorNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()

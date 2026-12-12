import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    pkg_share = get_package_share_directory('esp32s3_cam_bridge')
    default_params_file = os.path.join(pkg_share, 'config', 'cam_bridge.yaml')
    default_stream_url = os.environ.get(
        'ESP32_STREAM_URL', 'http://192.168.1.100:81/stream'
    )

    stream_url_arg = DeclareLaunchArgument(
        'stream_url',
        default_value=default_stream_url,
        description='HTTP MJPEG stream URL from ESP32-S3 camera',
    )
    frame_id_arg = DeclareLaunchArgument(
        'frame_id',
        default_value='esp32s3_cam_optical_frame',
        description='TF frame_id stamped on published camera messages',
    )
    params_file_arg = DeclareLaunchArgument(
        'params_file',
        default_value=default_params_file,
        description='Path to YAML parameter file for mjpeg_bridge_node',
    )

    bridge_node = Node(
        package='esp32s3_cam_bridge',
        executable='mjpeg_bridge_node',
        name='mjpeg_bridge_node',
        output='screen',
        parameters=[
            LaunchConfiguration('params_file'),
            {
                'stream_url': LaunchConfiguration('stream_url'),
                'frame_id': LaunchConfiguration('frame_id'),
            },
        ],
    )

    return LaunchDescription([
        stream_url_arg,
        frame_id_arg,
        params_file_arg,
        bridge_node,
    ])

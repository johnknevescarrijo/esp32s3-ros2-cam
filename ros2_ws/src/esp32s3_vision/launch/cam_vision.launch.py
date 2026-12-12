import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    bridge_share = get_package_share_directory('esp32s3_cam_bridge')
    vision_share = get_package_share_directory('esp32s3_vision')

    default_bridge_params = os.path.join(bridge_share, 'config', 'cam_bridge.yaml')
    default_vision_params = os.path.join(vision_share, 'config', 'vision_processor.yaml')
    default_rviz_config = os.path.join(vision_share, 'rviz', 'esp32s3_cam.rviz')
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
    mode_arg = DeclareLaunchArgument(
        'mode',
        default_value='motion',
        description='OpenCV processing mode: motion, edges, or both',
    )
    use_rviz_arg = DeclareLaunchArgument(
        'use_rviz',
        default_value='false',
        description='Launch RViz2 preconfigured for raw and vision image topics',
    )

    bridge_node = Node(
        package='esp32s3_cam_bridge',
        executable='mjpeg_bridge_node',
        name='mjpeg_bridge_node',
        output='screen',
        parameters=[
            default_bridge_params,
            {
                'stream_url': LaunchConfiguration('stream_url'),
                'frame_id': LaunchConfiguration('frame_id'),
            },
        ],
    )

    vision_node = Node(
        package='esp32s3_vision',
        executable='vision_processor_node',
        name='vision_processor_node',
        output='screen',
        parameters=[
            default_vision_params,
            {
                'mode': LaunchConfiguration('mode'),
            },
        ],
    )

    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        arguments=['-d', default_rviz_config],
        condition=IfCondition(LaunchConfiguration('use_rviz')),
    )

    return LaunchDescription([
        stream_url_arg,
        frame_id_arg,
        mode_arg,
        use_rviz_arg,
        bridge_node,
        vision_node,
        rviz_node,
    ])

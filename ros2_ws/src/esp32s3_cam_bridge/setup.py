from glob import glob
import os
from setuptools import find_packages, setup

package_name = 'esp32s3_cam_bridge'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='John',
    maintainer_email='john@example.com',
    description='ROS 2 Jazzy bridge node converting ESP32-S3 HTTP MJPEG streams into sensor_msgs topics.',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'mjpeg_bridge_node = esp32s3_cam_bridge.mjpeg_bridge_node:main',
        ],
    },
)

from glob import glob
import os
from setuptools import find_packages, setup

package_name = 'esp32s3_vision'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='John',
    maintainer_email='john@example.com',
    description='ROS 2 Jazzy OpenCV vision processing node, RViz2 config, and integrated launch for ESP32-S3 camera.',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'vision_processor_node = esp32s3_vision.vision_processor_node:main',
        ],
    },
)

from setuptools import setup, find_packages
import os
from glob import glob

package_name = 'mavpy'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'models'), glob('mavpy/models/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='jetson',
    maintainer_email='jetson@todo.todo',
    description='ORCA sensor, control bridge, teleop, and qualification nodes',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            # ROV-Guard / Teleoperation
            'supervisory_control = mavpy.supervisory_control:main',
            'fail_safe = mavpy.fail_safe:main',
            'control_bridge = mavpy.control_bridge:main',

            # Sensors
            'depth_node = mavpy.depth_node:main',
            'attitude_node = mavpy.attitude_node:main',
            'proximity_node = mavpy.proximity_node:main',

            # Vision / missions
            'camera_gate_node = mavpy.camera_gate_node:main',
            'qualification_mission = mavpy.qualification_mission:main',
            'qualification_nembak = mavpy.qualification_nembak:main',
            'qualification_rate_limited = mavpy.qualification_rate_limited:main',
            'qualification_nembak_rate_limited = mavpy.qualification_nembak_rate_limited:main',

            # Legacy utilities
            'joy = mavpy.joy:main',
            'keyboard = mavpy.keyboard:main',
            'lora = mavpy.lora:main',
            'test_pwm_respon = mavpy.test_pwm_respon:main',
            'camera_final = mavpy.camera_final:main',
            'final = mavpy.final:main',
        ],
    },
)

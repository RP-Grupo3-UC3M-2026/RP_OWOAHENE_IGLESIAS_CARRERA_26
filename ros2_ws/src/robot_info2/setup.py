from setuptools import setup

PACKAGE_NAME = 'robot_info2'

setup(
    name=PACKAGE_NAME,
    version='1.0.0',
    packages=[PACKAGE_NAME],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + PACKAGE_NAME]),
        ('share/' + PACKAGE_NAME, ['package.xml', 'README.md']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Group 3 (Owoahene, Iglesias, Carrera)',
    maintainer_email='157798776+alejandrocarrerap@users.noreply.github.com',
    description='ROS2 listener of the Mars Rover /keyboard_control commands (bridged from ROS1).',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'robot_info2_node = robot_info2.robot_info2_node:main',
        ],
    },
)

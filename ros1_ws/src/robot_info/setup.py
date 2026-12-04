"""Installs the importable package src/robot_info (used through catkin_python_setup in CMakeLists.txt)."""
from distutils.core import setup

from catkin_pkg.python_setup import generate_distutils_setup

setup_args = generate_distutils_setup(
    packages=["robot_info"],
    package_dir={"": "src"},
)

setup(**setup_args)

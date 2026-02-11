# Copyright 2025 The mmc5603_compass Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""Launch file for mmc5603_compass package."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Generate launch description for MMC5603 compass node."""
    pkg_dir = get_package_share_directory('mmc5603_compass')
    default_params = os.path.join(pkg_dir, 'config', 'mmc5603_params.yaml')

    return LaunchDescription([
        # ── Launch arguments (override on CLI) ────────
        DeclareLaunchArgument(
            'params_file',
            default_value=default_params,
            description='Full path to the parameter YAML file',
        ),

        # ── MMC5603 Compass Node ─────────────────────
        Node(
            package='mmc5603_compass',
            executable='mmc5603_node.py',
            name='mmc5603_compass_node',
            output='screen',
            parameters=[LaunchConfiguration('params_file')],
            remappings=[
                ('mag/data', 'mag/data'),
            ],
        ),
    ])

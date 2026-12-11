#!/usr/bin/env python3
"""info_ros2_node: ROS2 (Foxy) listener of the Mars Rover game.

The ROS1 control_node publishes the player's commands on /keyboard_control (std_msgs/String).
ros1_bridge (dynamic_bridge --bridge-all-topics) forwards them to ROS2, where this node:
  * logs every command it receives (with a running message number),
  * logs a summary with the number of commands per direction every ~summary_period seconds.

If the optional ROS2 message package robot_info_msgs is available (EXTRA part, custom message bridged
with mapping rules), it also logs the player data published on /user_information. Without it the node
works the same, it just skips that subscription.
"""

from collections import Counter

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

try:  # EXTRA: custom message bridged from ROS1 (robotinfo_msgs -> robot_info_msgs)
    from robot_info_msgs.msg import GameUserMsg
except ImportError:
    GameUserMsg = None

NODE_NAME = 'info_ros2_node'
TOPIC_KEYBOARD_CONTROL = '/keyboard_control'
TOPIC_USER_INFORMATION = '/user_information'
QUEUE_DEPTH = 10
DIRECTIONS = ('UP', 'DOWN', 'LEFT', 'RIGHT')
DEFAULT_SUMMARY_PERIOD = 5.0  # seconds between two per-direction summaries
SUMMARY_PARAM = 'summary_period'


class RobotInfo2Node(Node):
    """Subscribes to /keyboard_control and keeps per-command statistics inside the class."""

    def __init__(self):
        super().__init__(NODE_NAME)
        self.declare_parameter(SUMMARY_PARAM, DEFAULT_SUMMARY_PERIOD)
        summary_period = self.get_parameter(SUMMARY_PARAM).value
        self.command_counts = Counter()  # command -> number of messages received
        self.total_messages = 0
        self.last_summary_total = 0
        self.keyboard_subscription = self.create_subscription(
            String, TOPIC_KEYBOARD_CONTROL, self.on_keyboard_command, QUEUE_DEPTH)
        self.user_subscription = self.create_user_subscription()
        self.summary_timer = self.create_timer(summary_period, self.log_summary)
        self.get_logger().info(
            'info_ros2_node started: listening to %s (summary every %.1f s).'
            % (TOPIC_KEYBOARD_CONTROL, summary_period))

    def create_user_subscription(self):
        """Subscribe to /user_information when robot_info_msgs exists (EXTRA); return None otherwise."""
        if GameUserMsg is None:
            self.get_logger().info(
                'robot_info_msgs not found: %s will not be logged (only needed for the EXTRA part).'
                % TOPIC_USER_INFORMATION)
            return None
        # The Foxy dynamic_bridge publishes every bridged topic (except /tf_static) with VOLATILE
        # durability, so the subscription must be volatile too: a transient_local one would be
        # QoS-incompatible and never receive anything. info_user_node advertises the topic before asking
        # the player's data, so the bridge already exists when the message is published.
        self.get_logger().info('robot_info_msgs found: also listening to %s.' % TOPIC_USER_INFORMATION)
        return self.create_subscription(
            GameUserMsg, TOPIC_USER_INFORMATION, self.on_user_information, QUEUE_DEPTH)

    # --- Callbacks --------------------------------------------------------------
    def on_keyboard_command(self, msg):
        """Count and log one command received from ROS1."""
        command = msg.data.strip().upper()
        self.total_messages += 1
        self.command_counts[command] += 1
        if command in DIRECTIONS:
            self.get_logger().info('[#%d] Direction received: %s' % (self.total_messages, command))
        elif command:
            self.get_logger().info('[#%d] Command received: %s' % (self.total_messages, command))
        else:
            self.get_logger().warn('[#%d] Empty command received.' % self.total_messages)

    def on_user_information(self, msg):
        """Log the player data (EXTRA: custom message bridged from ROS1)."""
        self.get_logger().info(
            'Player information from ROS1: name=%r, username=%r, age=%d' % (msg.name, msg.username, msg.age))

    def log_summary(self):
        """Log how many commands of each direction (and other commands) were received so far."""
        if self.total_messages == self.last_summary_total:
            return  # nothing new since the last summary: keep the log quiet
        self.last_summary_total = self.total_messages
        directions = ', '.join('%s=%d' % (name, self.command_counts[name]) for name in DIRECTIONS)
        others = sum(count for name, count in self.command_counts.items() if name not in DIRECTIONS)
        self.get_logger().info(
            'Summary: %d messages | %s | other commands=%d' % (self.total_messages, directions, others))


def main(args=None):
    """Create the node and spin until Ctrl+C."""
    rclpy.init(args=args)
    node = RobotInfo2Node()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.get_logger().info('Ctrl+C received, shutting down info_ros2_node.')
    finally:
        node.log_summary()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()

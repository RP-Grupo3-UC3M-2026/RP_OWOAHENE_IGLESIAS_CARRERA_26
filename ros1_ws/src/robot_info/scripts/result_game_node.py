#!/usr/bin/env python3
"""result_game_node: shows the final result of every game in the terminal.

Subscribes to /user_information (player data) and /result_information (final score).
"""

import threading

import rospy
from std_msgs.msg import Int64
from robotinfo_msgs.msg import GameUserMsg

from robot_info import config as cfg


class ResultGameNode:
    """Stores the player and prints a final message box each time a score arrives."""

    def __init__(self):
        rospy.init_node("result_game_node")
        self.lock = threading.Lock()  # callbacks run in different threads
        self.name = ""
        self.username = ""
        self.age = 0
        self.games_finished = 0
        rospy.Subscriber(cfg.TOPIC_USER_INFORMATION, GameUserMsg, self.on_user_information)
        rospy.Subscriber(cfg.TOPIC_RESULT_INFORMATION, Int64, self.on_result_information)
        rospy.loginfo("result_game_node started. Waiting for the player and the final score.")

    def on_user_information(self, message):
        """Store the player data."""
        with self.lock:
            self.name = message.name
            self.username = message.username
            self.age = message.age
        rospy.loginfo("Player stored: name='%s', username='%s', age=%d", message.name, message.username, message.age)

    def on_result_information(self, message):
        """A game finished: print the final message box."""
        with self.lock:
            self.games_finished += 1
            username = self.username or "(unknown player)"
            game_number = self.games_finished
        score = message.data
        rospy.loginfo("Final score received for '%s': %d (game %d)", username, score, game_number)
        self.print_result_box(username, score, game_number)

    @staticmethod
    def print_result_box(username, score, game_number):
        """Print a clear box with the username and the final score."""
        lines = ["MARS ROVER - GAME {} FINISHED".format(game_number),
                 "Player: {}".format(username),
                 "Final score: {}".format(score)]
        border = "+" + "=" * (cfg.RESULT_BOX_WIDTH + 2) + "+"
        print("\n" + border)
        for line in lines:
            print("| " + line.center(cfg.RESULT_BOX_WIDTH) + " |")
        print(border + "\n", flush=True)

    @staticmethod
    def run():
        """Process callbacks until shutdown."""
        rospy.spin()


def main():
    try:
        ResultGameNode().run()
    except rospy.ROSInterruptException:
        pass


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""result_game_node: shows the final result of every game in the terminal.

Subscribes to /user_information (player data) and /result_information (final score). When a score arrives
it prints a final message box and asks game_node, with the /user_score service, which percentage of the
all-time high score the player's best score is.
"""

import threading

import rospy
from std_msgs.msg import Int64
from robotinfo_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import GetUserScore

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
        self.user_score_client = rospy.ServiceProxy(cfg.SERVICE_USER_SCORE, GetUserScore)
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
        """A game finished: print the final message box, then ask /user_score for the percentage."""
        with self.lock:
            self.games_finished += 1
            username = self.username
            game_number = self.games_finished
        score = message.data
        shown_name = username or "(unknown player)"
        rospy.loginfo("Final score received for '%s': %d (game %d)", shown_name, score, game_number)
        self.print_result_box(shown_name, score, game_number)
        self.print_percentage(username, self.request_percentage(username))

    def request_percentage(self, username):
        """Call /user_score for the username; None if the service is not available."""
        try:
            self.user_score_client.wait_for_service(timeout=cfg.SERVICE_WAIT_SECONDS)
            percentage = self.user_score_client(username).score
        except (rospy.ROSException, rospy.ServiceException) as error:
            rospy.logerr("Could not call %s: %s", cfg.SERVICE_USER_SCORE, error)
            return None
        rospy.loginfo("%s answered %d for '%s'.", cfg.SERVICE_USER_SCORE, percentage, username)
        return percentage

    @staticmethod
    def print_percentage(username, percentage):
        """Print the percentage of the all-time high score (or why it is not available)."""
        if percentage is None:
            text = "Percentage not available ({} did not answer).".format(cfg.SERVICE_USER_SCORE)
        elif percentage == cfg.PERCENT_UNKNOWN:
            text = "No finished game found for '{}' ({} answered {}).".format(
                username, cfg.SERVICE_USER_SCORE, cfg.PERCENT_UNKNOWN)
        else:
            text = "Best score of '{}' = {}% of the all-time high score.".format(username, percentage)
        print("  " + text + "\n", flush=True)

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

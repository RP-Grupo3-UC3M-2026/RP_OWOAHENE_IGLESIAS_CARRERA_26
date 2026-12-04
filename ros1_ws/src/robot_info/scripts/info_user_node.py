#!/usr/bin/env python3
"""info_user_node: asks the player's data in the terminal and publishes it on /user_information.

The message is latched, so game_node and result_game_node receive it even if they start later.
"""

import rospy
from robotinfo_msgs.msg import GameUserMsg

from robot_info import config as cfg


class InfoUserNode:
    """Collects full name, username and age interactively and publishes them as a GameUserMsg."""

    def __init__(self):
        rospy.init_node("info_user_node")
        self.publisher = rospy.Publisher(cfg.TOPIC_USER_INFORMATION, GameUserMsg, queue_size=1, latch=True)
        self.name = ""
        self.username = ""
        self.age = 0
        rospy.loginfo("info_user_node started. Please enter the player information.")

    # --- Terminal input -------------------------------------------------------
    @staticmethod
    def ask_text(prompt, allow_spaces):
        """Ask until the answer is not empty (and has no spaces if allow_spaces is False)."""
        while not rospy.is_shutdown():
            answer = input(prompt).strip()
            if not answer:
                print("  -> It cannot be empty, try again.")
            elif not allow_spaces and " " in answer:
                print("  -> It cannot contain spaces, try again.")
            else:
                return answer
        return ""

    @staticmethod
    def ask_age(prompt):
        """Ask until the answer is an integer between USER_AGE_MIN and USER_AGE_MAX."""
        while not rospy.is_shutdown():
            answer = input(prompt).strip()
            try:
                age = int(answer)
            except ValueError:
                print("  -> The age must be a whole number, try again.")
                continue
            if cfg.USER_AGE_MIN <= age <= cfg.USER_AGE_MAX:
                return age
            print("  -> The age must be between {} and {}, try again.".format(cfg.USER_AGE_MIN, cfg.USER_AGE_MAX))
        return 0

    def ask_user_information(self):
        """Fill name, username and age from the terminal."""
        print("\n=== MARS ROVER - PLAYER INFORMATION ===")
        self.name = self.ask_text("Full name: ", allow_spaces=True)
        self.username = self.ask_text("Username (no spaces): ", allow_spaces=False)
        self.age = self.ask_age("Age: ")

    # --- ROS ------------------------------------------------------------------
    def publish_user_information(self):
        """Publish the stored player data once (latched) on /user_information."""
        message = GameUserMsg(name=self.name, username=self.username, age=self.age)
        self.publisher.publish(message)
        rospy.loginfo("Player information published on %s: name='%s', username='%s', age=%d",
                      cfg.TOPIC_USER_INFORMATION, self.name, self.username, self.age)

    def run(self):
        """Ask the data, publish it and stay alive so the latched message remains available."""
        self.ask_user_information()
        if rospy.is_shutdown():
            return
        self.publish_user_information()
        rospy.loginfo("Waiting (the player information stays available). Press Ctrl+C to exit.")
        rospy.spin()


def main():
    try:
        InfoUserNode().run()
    except (KeyboardInterrupt, EOFError):
        rospy.logwarn("info_user_node stopped before the player information was complete.")
    except rospy.ROSInterruptException:
        pass


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""info_user_node: asks the player's data in the terminal and publishes it on /user_information.

The message is latched, so game_node and result_game_node receive it even if they start later.
Then it asks the difficulty and sends it to game_node with the /difficulty service. It keeps offering to
change the difficulty, so after a RESTART (back to the welcome phase) a new one can be chosen.
"""

import rospy
from robotinfo_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import SetGameDifficulty

from robot_info import config as cfg
from robot_info.difficulty import DEFAULT_DIFFICULTY, DIFFICULTY_MULTIPLIERS, normalize_difficulty


class InfoUserNode:
    """Collects full name, username and age interactively and publishes them as a GameUserMsg."""

    def __init__(self):
        rospy.init_node("info_user_node")
        self.publisher = rospy.Publisher(cfg.TOPIC_USER_INFORMATION, GameUserMsg, queue_size=1, latch=True)
        self.name = ""
        self.username = ""
        self.age = 0
        self.difficulty = DEFAULT_DIFFICULTY
        self.difficulty_client = rospy.ServiceProxy(cfg.SERVICE_DIFFICULTY, SetGameDifficulty)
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

    @staticmethod
    def ask_difficulty(prompt, default):
        """Ask until the answer is easy, medium or hard (any case); empty input means default."""
        options = "/".join(DIFFICULTY_MULTIPLIERS)
        while not rospy.is_shutdown():
            answer = input(prompt).strip()
            if not answer:
                return default
            difficulty = normalize_difficulty(answer)
            if difficulty is not None:
                return difficulty
            print("  -> Unknown difficulty '{}', use {}.".format(answer, options))
        return default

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

    def request_difficulty(self, difficulty):
        """Call /difficulty (waiting for game_node up to SERVICE_WAIT_SECONDS) and log the answer."""
        try:
            self.difficulty_client.wait_for_service(timeout=cfg.SERVICE_WAIT_SECONDS)
        except rospy.ROSException:
            rospy.logerr("Service %s not available after %.0f s: is game_node running? Difficulty not sent.",
                         cfg.SERVICE_DIFFICULTY, cfg.SERVICE_WAIT_SECONDS)
            return False
        try:
            success = self.difficulty_client(difficulty).success
        except rospy.ServiceException as error:
            rospy.logerr("Call to %s failed: %s", cfg.SERVICE_DIFFICULTY, error)
            return False
        if success:
            self.difficulty = difficulty
            rospy.loginfo("%s '%s' -> success: True. Difficulty set.", cfg.SERVICE_DIFFICULTY, difficulty)
        else:
            rospy.logwarn("%s '%s' -> success: False (the difficulty can only change on the welcome screen).",
                          cfg.SERVICE_DIFFICULTY, difficulty)
        return success

    def offer_difficulty_changes(self):
        """Keep asking for a new difficulty (Enter keeps it). Without a terminal (stdin closed) just spin."""
        prompt = "New difficulty for the next game (easy/medium/hard, Enter = keep {}): "
        try:
            while not rospy.is_shutdown():
                difficulty = self.ask_difficulty(prompt.format(self.difficulty), None)
                if difficulty is not None:
                    self.request_difficulty(difficulty)
        except EOFError:
            rospy.loginfo("No more terminal input: staying alive (the player information stays available).")
            rospy.spin()

    def run(self):
        """Ask the data, publish it, send the difficulty and stay alive so the latched message remains."""
        self.ask_user_information()
        if rospy.is_shutdown():
            return
        self.publish_user_information()
        prompt = "Difficulty (easy/medium/hard, Enter = {}): ".format(DEFAULT_DIFFICULTY)
        try:
            difficulty = self.ask_difficulty(prompt, DEFAULT_DIFFICULTY)
        except EOFError:
            difficulty = DEFAULT_DIFFICULTY
            rospy.logwarn("No terminal input for the difficulty: using %s.", DEFAULT_DIFFICULTY)
        self.request_difficulty(difficulty)
        self.offer_difficulty_changes()


def main():
    try:
        InfoUserNode().run()
    except (KeyboardInterrupt, EOFError):
        rospy.logwarn("info_user_node stopped before the player information was complete.")
    except rospy.ROSInterruptException:
        pass


if __name__ == "__main__":
    main()

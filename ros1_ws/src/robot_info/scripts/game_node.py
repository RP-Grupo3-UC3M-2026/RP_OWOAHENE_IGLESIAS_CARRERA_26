#!/usr/bin/env python3
"""game_node: the Mars Rover game driven by ROS.

Three phases, each a method of GameNode: welcome_phase() (waits for /user_information), game_phase()
(the full game, moved only by /keyboard_control) and final_phase() (score published on /result_information).
It serves /difficulty (only in phase1) and /user_score, and keeps the private parameters user_name,
change_player_color (re-read every second: the rover color changes live) and screen_param.
ROS callbacks (topics and services) only push data into thread-safe queues; the pygame loop in the main
thread consumes them, so the game state is only touched by the main thread.
"""

import queue
import time

import rospy
from std_msgs.msg import Int64, String
from robotinfo_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import (GetUserScore, GetUserScoreResponse, SetGameDifficulty,
                                SetGameDifficultyResponse)

from robot_info import config as cfg
from robot_info import game_logic as logic
from robot_info.difficulty import normalize_difficulty
from robot_info.pending_call import PendingCall
from robot_info.renderer import Renderer


class GameNode:
    """Owns the game state, the player, the best scores and every ROS interface of the game."""

    def __init__(self):
        rospy.init_node("game_node")
        self.user_messages = queue.Queue()  # GameUserMsg received by the callback
        self.command_messages = queue.Queue()  # (command, arrival time) received by the callback
        self.service_calls = queue.Queue()  # PendingCall objects waiting for the main loop
        self.player = None  # {"name", "username", "age"} once /user_information arrived
        self.best_scores = {}  # username -> best final score
        self.direction_times = {}  # direction -> time of its last message (monotonic seconds)
        self.state = logic.GameState(high_score=logic.load_high_score())
        self.final_percentage = 0
        self.phase = cfg.PHASE_WELCOME
        self.running = True
        self.next_param_refresh = 0.0  # monotonic time of the next change_player_color read
        self.rejected_color = None  # last invalid color value warned about (to warn only once per value)
        self.init_parameters()
        self.result_publisher = rospy.Publisher(cfg.TOPIC_RESULT_INFORMATION, Int64, queue_size=cfg.QUEUE_SIZE)
        rospy.Subscriber(cfg.TOPIC_USER_INFORMATION, GameUserMsg, self.on_user_information)
        rospy.Subscriber(cfg.TOPIC_KEYBOARD_CONTROL, String, self.on_keyboard_control)
        rospy.Service(cfg.SERVICE_DIFFICULTY, SetGameDifficulty, self.on_difficulty_request)
        rospy.Service(cfg.SERVICE_USER_SCORE, GetUserScore, self.on_user_score_request)
        self.renderer = Renderer(cfg.GAME_WINDOW_TITLE)
        self.phase_methods = {cfg.PHASE_WELCOME: self.welcome_phase, cfg.PHASE_GAME: self.game_phase,
                              cfg.PHASE_FINAL: self.final_phase}
        rospy.loginfo("game_node started (high score %d). Services %s and %s ready.", self.state.high_score,
                      cfg.SERVICE_DIFFICULTY, cfg.SERVICE_USER_SCORE)
        self.start_welcome_phase()

    # --- ROS callbacks (other threads: they only queue the data) -----------------
    def on_user_information(self, message):
        """Queue the player data for the main loop."""
        self.user_messages.put(message)

    def on_keyboard_control(self, message):
        """Queue a valid command with its arrival time; warn about unknown ones."""
        command = message.data.strip().upper()
        if command in cfg.VALID_COMMANDS:
            self.command_messages.put((command, time.monotonic()))
        else:
            rospy.logwarn("Unknown command on %s ignored: '%s'", cfg.TOPIC_KEYBOARD_CONTROL, message.data)

    def on_difficulty_request(self, request):
        """/difficulty: let the main loop decide (it owns the phase and the difficulty)."""
        success = self.forward_call(cfg.SERVICE_DIFFICULTY, request, False)
        return SetGameDifficultyResponse(success=success)

    def on_user_score_request(self, request):
        """/user_score: let the main loop compute the percentage (it owns the scores)."""
        percentage = self.forward_call(cfg.SERVICE_USER_SCORE, request, cfg.PERCENT_UNKNOWN)
        return GetUserScoreResponse(score=percentage)

    def forward_call(self, service_name, request, fallback):
        """Queue the request for the main loop and wait for its answer (fallback if it does not answer)."""
        call = PendingCall(service_name, request)
        self.service_calls.put(call)
        response = call.wait(cfg.SERVICE_ANSWER_SECONDS)
        if response is None:
            rospy.logerr("%s: the game loop did not answer in %.1f s.", service_name, cfg.SERVICE_ANSWER_SECONDS)
            return fallback
        return response

    # --- Parameters (main thread) ---------------------------------------------
    def init_parameters(self):
        """Create the three private parameters (the launch file may already have given them values)."""
        rospy.set_param(cfg.PARAM_USER_NAME, rospy.get_param(cfg.PARAM_USER_NAME, ""))
        self.refresh_player_color()
        rospy.set_param(cfg.PARAM_PLAYER_COLOR, self.state.player_color)
        rospy.set_param(cfg.PARAM_SCREEN, self.phase)

    def refresh_player_color(self):
        """Read change_player_color and apply it if it is a valid color (1 red, 2 purple, 3 blue)."""
        value = rospy.get_param(cfg.PARAM_PLAYER_COLOR, self.state.player_color)
        color = value if isinstance(value, int) and not isinstance(value, bool) else None
        if color not in cfg.PLAYER_COLORS:
            if value != self.rejected_color:
                rospy.logwarn("Invalid %s value %r (use 1 red, 2 purple or 3 blue): keeping %s.",
                              cfg.PARAM_PLAYER_COLOR, value, cfg.PLAYER_COLOR_NAMES[self.state.player_color])
                self.rejected_color = value
            return
        self.rejected_color = None
        if color != self.state.player_color:
            self.state.player_color = color
            rospy.loginfo("Rover color changed to %s (%d).", cfg.PLAYER_COLOR_NAMES[color], color)

    def refresh_parameters_periodically(self):
        """Re-read change_player_color about once per second."""
        now = time.monotonic()
        if now >= self.next_param_refresh:
            self.next_param_refresh = now + cfg.PARAM_REFRESH_SECONDS
            self.refresh_player_color()

    def set_phase(self, phase):
        """Change the current phase and publish it in the screen_param parameter."""
        self.phase = phase
        rospy.set_param(cfg.PARAM_SCREEN, phase)

    # --- Service requests (main thread) ---------------------------------------
    def process_service_calls(self):
        """Answer every queued service request with the current game data."""
        while not self.service_calls.empty():
            call = self.service_calls.get()
            if call.service_name == cfg.SERVICE_DIFFICULTY:
                call.answer(self.change_difficulty(call.request.change_difficulty))
            else:
                call.answer(self.user_score_percentage(call.request.username))

    def change_difficulty(self, value):
        """Change the difficulty if the game is in the welcome phase and the value is valid."""
        difficulty = normalize_difficulty(value)
        if self.phase != cfg.PHASE_WELCOME:
            rospy.logwarn("%s '%s' rejected: the difficulty can only change in %s (now in %s).",
                          cfg.SERVICE_DIFFICULTY, value, cfg.PHASE_WELCOME, self.phase)
            return False
        if difficulty is None:
            rospy.logwarn("%s '%s' rejected: use easy, medium or hard.", cfg.SERVICE_DIFFICULTY, value)
            return False
        self.state.difficulty = difficulty
        rospy.loginfo("Difficulty set to %s.", difficulty)
        return True

    def user_score_percentage(self, username):
        """Best final score of the user as a percentage of the all-time high score, or -1 if unknown."""
        if username not in self.best_scores:
            rospy.logwarn("%s: no finished game for user '%s', answering %d.", cfg.SERVICE_USER_SCORE,
                          username, cfg.PERCENT_UNKNOWN)
            return cfg.PERCENT_UNKNOWN
        percentage = logic.score_percentage(self.best_scores[username], self.state.high_score)
        rospy.loginfo("%s: '%s' best score %d is %d%% of the record %d.", cfg.SERVICE_USER_SCORE, username,
                      self.best_scores[username], percentage, self.state.high_score)
        return percentage

    # --- Queued data (main thread) --------------------------------------------
    def process_user_messages(self):
        """Store the newest player data."""
        while not self.user_messages.empty():
            message = self.user_messages.get()
            self.player = {"name": message.name, "username": message.username, "age": message.age}
            rospy.set_param(cfg.PARAM_USER_NAME, message.username)
            rospy.loginfo("Player received: name='%s', username='%s', age=%d",
                          message.name, message.username, message.age)

    def take_commands(self):
        """Empty the command queue: directions refresh their "held" time, the other commands are returned."""
        commands = []
        while not self.command_messages.empty():
            command, arrival = self.command_messages.get()
            if command in cfg.DIRECTION_COMMANDS:
                self.direction_times[command] = arrival
            else:
                commands.append(command)
        return commands

    def held_directions(self):
        """Directions received less than DIRECTION_HOLD_SECONDS ago."""
        now = time.monotonic()
        return [direction for direction, arrival in self.direction_times.items()
                if now - arrival <= cfg.DIRECTION_HOLD_SECONDS]

    # --- Phase 1: welcome -----------------------------------------------------
    def start_welcome_phase(self):
        """Go to the welcome screen (the player, if any, is kept)."""
        self.set_phase(cfg.PHASE_WELCOME)
        self.state.screen = cfg.START
        self.direction_times.clear()
        rospy.loginfo("Welcome phase started.")

    def welcome_phase(self, commands, dt):
        """Wait for the player information and for START; QUIT closes the game."""
        for command in commands:
            if command == cfg.COMMAND_START:
                if self.player is None:
                    rospy.logwarn("START ignored: no player information received yet.")
                else:
                    self.start_game_phase()
                    return
            elif command == cfg.COMMAND_QUIT:
                rospy.loginfo("QUIT received in the welcome phase.")
                self.running = False
                return
        self.renderer.draw_frame(self.state, dt, self.phase, self.player)

    # --- Phase 2: game --------------------------------------------------------
    def start_game_phase(self):
        """Start a new run (high score, difficulty and rover color are kept)."""
        logic.reset_game(self.state)
        self.set_phase(cfg.PHASE_GAME)
        self.direction_times.clear()
        rospy.loginfo("Game phase started.")
        rospy.loginfo("Player '%s' playing on %s difficulty.", self.player["username"], self.state.difficulty)

    def game_phase(self, commands, dt):
        """Apply the one-shot commands, update the game for dt seconds and draw it.
        When the game over screen is reached, the final phase starts."""
        for command in commands:
            self.handle_game_command(command)
        self.update_game(dt)
        if self.state.screen == cfg.GAME_OVER:
            self.start_final_phase()
        self.renderer.draw_frame(self.state, dt, self.phase, self.player, self.final_percentage)

    def handle_game_command(self, command):
        """PAUSE (or QUIT, like ESC in the original game) toggles the pause; UPGRADE_n picks an upgrade card."""
        screen = self.state.screen
        if command in (cfg.COMMAND_PAUSE, cfg.COMMAND_QUIT) and screen in (cfg.PLAYING, cfg.PAUSED):
            logic.toggle_pause(self.state)
            rospy.loginfo("Game paused." if self.state.screen == cfg.PAUSED else "Game resumed.")
        elif command in cfg.UPGRADE_COMMANDS and screen == cfg.UPGRADE:
            choice = cfg.UPGRADE_COMMANDS.index(command)
            if choice < len(self.state.upgrade_choices):
                upgrade_id = self.state.upgrade_choices[choice]
                logic.select_upgrade(self.state, upgrade_id)
                rospy.loginfo("Upgrade chosen: %s (level %d).", cfg.UPGRADES[upgrade_id]["name"],
                              logic.upgrade_level(self.state, upgrade_id))
        else:
            rospy.logdebug("Command %s ignored on the %s screen.", command, screen)

    def update_game(self, dt):
        """One frame of the original game update. PAUSED and UPGRADE update nothing, so every effect
        stays frozen there."""
        state = self.state
        if state.screen != cfg.PLAYING:
            return
        logic.update_screen_effects(state, dt)  # shake and flash keep going during the hit-stop
        if state.hit_stop_time_left > 0:
            logic.update_hit_stop(state, dt)  # everything else stays frozen for a moment
        elif state.rover_destroyed:
            logic.update_particles(state, dt)  # the explosion plays out over the frozen world
            logic.update_floating_texts(state, dt)
            logic.update_game_over_delay(state, dt)
        else:
            command = logic.movement_command(self.held_directions())
            logic.apply_command(state, command, dt)
            logic.update_rover_heading(state, dt)
            logic.spawn_wheel_dust(state, dt)
            logic.apply_wind(state, dt)
            logic.update_world_look(state, dt)
            logic.update_events(state, dt)
            logic.update_level_message(state, dt)
            logic.update_combo(state, dt)
            logic.update_samples(state, dt)
            logic.update_magnet(state, dt)
            logic.check_sample_collection(state)
            logic.update_powerups(state, dt)
            logic.update_rocks(state, dt)
            logic.update_drones(state, dt)
            logic.check_collisions(state, dt)
            logic.update_near_misses(state)
            logic.update_floating_texts(state, dt)
            logic.update_particles(state, dt)
            logic.open_upgrade_screen(state)  # only opens if a level up earned an upgrade this frame

    # --- Phase 3: final -------------------------------------------------------
    def start_final_phase(self):
        """Calculate the final score, keep the best one of the player, save the record and publish the score."""
        self.set_phase(cfg.PHASE_FINAL)
        rospy.loginfo("Final phase reached, calculating score.")
        score = self.state.score
        username = self.player["username"]
        self.best_scores[username] = max(score, self.best_scores.get(username, 0))
        if self.state.high_score > logic.load_high_score():
            logic.save_high_score(self.state.high_score)
        self.final_percentage = logic.score_percentage(self.best_scores[username], self.state.high_score)
        self.result_publisher.publish(Int64(data=score))
        rospy.loginfo("Final score of '%s': %d (best %d, %d%% of the record %d). Published on %s.",
                      username, score, self.best_scores[username], self.final_percentage,
                      self.state.high_score, cfg.TOPIC_RESULT_INFORMATION)

    def final_phase(self, commands, dt):
        """Show the final screen. RESTART (or START) goes back to the welcome phase; QUIT closes the game."""
        for command in commands:
            if command in (cfg.COMMAND_RESTART, cfg.COMMAND_START):
                rospy.loginfo("Restart requested by '%s'.", self.player["username"])
                self.start_welcome_phase()
                return
            if command == cfg.COMMAND_QUIT:
                rospy.loginfo("QUIT received in the final phase.")
                self.running = False
                return
        self.renderer.draw_frame(self.state, dt, self.phase, self.player, self.final_percentage)

    # --- Main loop ------------------------------------------------------------
    def run(self):
        """Run the current phase every frame until QUIT, window close or ROS shutdown."""
        try:
            while self.running and not rospy.is_shutdown():
                dt = self.renderer.tick()
                if self.renderer.window_closed():
                    rospy.loginfo("Game window closed.")
                    break
                self.process_user_messages()
                self.process_service_calls()
                self.refresh_parameters_periodically()
                self.phase_methods[self.phase](self.take_commands(), dt)
        finally:
            self.renderer.close()
            rospy.loginfo("game_node closed cleanly.")
            if not rospy.is_shutdown():
                rospy.signal_shutdown("game closed")


def main():
    try:
        GameNode().run()
    except rospy.ROSInterruptException:
        pass


if __name__ == "__main__":
    main()

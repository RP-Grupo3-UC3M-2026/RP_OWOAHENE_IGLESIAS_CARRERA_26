#!/usr/bin/env python3
"""Unit tests of the pure game logic (no pygame window, no ROS master needed).

Run: python3 test/test_game_logic.py   (after sourcing ros1_ws/devel/setup.bash)
"""

import os
import random
import tempfile
import unittest

from robot_info import config as cfg
from robot_info import game_logic as logic
from robot_info.difficulty import difficulty_multiplier, normalize_difficulty

FRAME = 1 / cfg.FPS


class GameLogicTest(unittest.TestCase):

    def setUp(self):
        random.seed(1)
        os.environ[cfg.HIGH_SCORE_DIR_ENV] = tempfile.mkdtemp()  # never touch the real high score file
        self.state = logic.GameState()
        logic.reset_game(self.state)

    def test_movement_command_diagonal(self):
        command = logic.movement_command([cfg.COMMAND_UP, cfg.COMMAND_RIGHT])
        self.assertEqual(command, {"linear_x": 1.0, "linear_y": -1.0})
        self.assertEqual(logic.movement_command([]), {"linear_x": 0.0, "linear_y": 0.0})

    def test_rover_moves_right(self):
        start_x = self.state.rover_x
        for _ in range(cfg.FPS // 2):
            logic.apply_command(self.state, logic.movement_command([cfg.COMMAND_RIGHT]), FRAME)
        self.assertGreater(self.state.rover_x, start_x + 50)

    def test_sample_collection_scores(self):
        self.state.samples = [{"x": self.state.rover_x, "y": self.state.rover_y, "golden": False, "time_left": 1}]
        logic.check_sample_collection(self.state)
        self.assertEqual(self.state.score, cfg.SAMPLE_POINTS)

    def test_difficulty(self):
        self.assertEqual(normalize_difficulty(" HARD "), "hard")
        self.assertIsNone(normalize_difficulty("impossible"))
        self.assertGreater(difficulty_multiplier("hard"), difficulty_multiplier("easy"))
        self.state.difficulty = "hard"
        logic.reset_game(self.state)
        self.assertEqual(self.state.difficulty, "hard")

    def test_full_run_reaches_game_over(self):
        """Standing still, the rocks and drones end the run: the GAME_OVER screen is reached."""
        for _ in range(cfg.FPS * 600):
            if self.state.screen == cfg.GAME_OVER:
                break
            if self.state.screen == cfg.UPGRADE:
                logic.select_upgrade(self.state, self.state.upgrade_choices[0])
            logic.update_screen_effects(self.state, FRAME)
            if self.state.hit_stop_time_left > 0:
                logic.update_hit_stop(self.state, FRAME)
            elif self.state.rover_destroyed:
                logic.update_game_over_delay(self.state, FRAME)
            else:
                logic.apply_command(self.state, logic.movement_command([]), FRAME)
                logic.update_samples(self.state, FRAME)
                logic.update_rocks(self.state, FRAME)
                logic.update_drones(self.state, FRAME)
                logic.check_collisions(self.state, FRAME)
        self.assertEqual(self.state.screen, cfg.GAME_OVER)
        self.assertEqual(self.state.lives, 0)

    def test_score_percentage(self):
        self.assertEqual(logic.score_percentage(50, 200), 25)
        self.assertEqual(logic.score_percentage(200, 200), cfg.PERCENT_FULL)
        self.assertEqual(logic.score_percentage(0, 0), cfg.PERCENT_FULL)


if __name__ == "__main__":
    unittest.main()

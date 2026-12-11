# robot_info (ROS1 Noetic)

The Mars Rover game as four ROS1 nodes. Full documentation: [main README](../../../README.md).

| Path | Content |
|---|---|
| `scripts/info_user_node.py` | Asks name / username / age (validated) → latched `/user_information`; asks the difficulty → `/difficulty` client. |
| `scripts/control_node.py` | "Rover Control Pad" pygame window → `/keyboard_control` (`std_msgs/String`, 30 Hz while a direction is held, param `~rate`). |
| `scripts/game_node.py` | `GameNode`: `welcome_phase()`, `game_phase()`, `final_phase()`; `/difficulty` and `/user_score` server; params `~user_name`, `~change_player_color`, `~screen_param`; publishes `/result_information`. |
| `scripts/result_game_node.py` | Prints the final result box and calls `/user_score`. |
| `src/robot_info/` | Importable package (installed by `setup.py` + `catkin_python_setup()`): `config.py`, `game_logic.py`, `renderer.py`, `difficulty.py`, `pending_call.py`. |
| `launch/robot_info.launch` | Whole game; `info_user_node` in an xterm. Args: `player_color` (1/2/3, default 2), `control_rate` (default 30). |
| `test/selftest.sh`, `test/test_game_logic.py` | Headless ROS test and unit tests of the game logic. |

```bash
source /opt/ros/noetic/setup.bash
cd ros1_ws && catkin_make && source devel/setup.bash
roslaunch robot_info robot_info.launch player_color:=3
# or, one terminal each: roscore; rosrun robot_info game_node.py; rosrun robot_info result_game_node.py;
#                        rosrun robot_info control_node.py; rosrun robot_info info_user_node.py
bash src/robot_info/test/selftest.sh
```

Dependencies: `rospy`, `std_msgs`, `robotinfo_msgs`, pygame ≥ 2.0 (`pip3 install --user pygame`), `xterm`.

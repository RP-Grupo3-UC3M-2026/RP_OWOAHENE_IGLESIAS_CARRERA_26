# Robot Programming — Final Assignment (ROS1 + ROS2) — Design Document

Read this whole file before doing anything. It is the single source of truth for
this project. The phases at the end tell you what to do in each session.

## Context
- Course: Robot Programming (UC3M, 3rd year Robotics). Group 3: Godfred Owoahene
  Ampim, Alberto Iglesias Gallego, Alejandro Carrera Pérez.
- Deadline: Sunday 13 December 2026, 23:59 (Aula Global). One submission per group.
- Goal: maximum grade (10 + the optional +1 extra). The professor values: clean
  code structure, game complexity, good README, good interface, correct Git branch
  handling (previous assignment rubric: GitHub branch 0.5 · gameplay 1.5 ·
  README 1.5 · interface 1.5 · code structure 2 · complexity 3).
- Starting point: the "Mars Rover" pygame game from the first assignment
  (`game.py`, 2816 lines, branch `Game` of the repo
  `alejandrocarrerap/RP_OWOAHENE_IGLESIAS_CARRERA_26`). Its `CLAUDE.md` in that
  branch explains the game design. It was already written to be migrated to ROS:
  UPPERCASE constants, all state in the `GameState` dataclass,
  `read_keyboard_command()` separated from `apply_command(state, command, dt)`.
  Keep ALL the game's features (samples, golden samples, rocks, drones, combo,
  near misses, power-ups, upgrades, events, levels, high score). Do not simplify
  the game: complexity is 3/10 of the grade.

## Environment (WSL)
- Ubuntu 20.04 + ROS1 Noetic (already installed) + ROS2 Foxy (install in Phase 3).
- Python 3.8: all code must run on Python 3.8 (no `match`, no `X | Y` types,
  no `list[int]` annotations, no walrus where avoidable).
- GUI works through WSLg (pygame windows open on Windows).
- There may be an old `~/catkin_ws` with a package also called `robot_info`
  (individual exercise). Do NOT source it and do not touch it. Check `~/.bashrc`:
  if it sources `~/catkin_ws/devel/setup.bash`, comment that line (tell the user).
- Never put `source /opt/ros/foxy/setup.bash` in `~/.bashrc`: ROS1 and ROS2 are
  sourced only in the terminals that need them.

## Repository layout (branch `ROS`)
All work goes on branch `ROS` (it exists on origin with only the initial commit).
One commit per meaningful step, clear English messages. Never commit build/,
devel/, install/, log/ folders.

```
RP_OWOAHENE_IGLESIAS_CARRERA_26/        (git repo, branch ROS)
├── README.md                           main README (see Documentation)
├── CLAUDE.md                           this file
├── .gitignore
├── ros1_ws/                            catkin workspace (ROS1 Noetic)
│   └── src/
│       ├── robotinfo_msgs/             message package
│       │   ├── msg/GameUserMsg.msg
│       │   ├── srv/GetUserScore.srv
│       │   ├── srv/SetGameDifficulty.srv
│       │   ├── CMakeLists.txt
│       │   └── package.xml
│       └── robot_info/                 game package (Python)
│           ├── scripts/                executable nodes (thin: create the class and spin)
│           │   ├── info_user_node.py
│           │   ├── game_node.py
│           │   ├── control_node.py
│           │   └── result_game_node.py
│           ├── src/robot_info/         importable Python package ("Option 1")
│           │   ├── __init__.py
│           │   ├── config.py           all constants (former top of game.py)
│           │   ├── game_logic.py       GameState + update rules (no pygame drawing, no ROS)
│           │   ├── renderer.py         all drawing (screens, HUD, sprites)
│           │   └── difficulty.py       easy/medium/hard multipliers
│           ├── launch/robot_info.launch
│           ├── setup.py                catkin_python_setup
│           ├── CMakeLists.txt
│           ├── package.xml
│           └── README.md
├── ros2_ws/                            colcon workspace (ROS2 Foxy)
│   └── src/
│       ├── robot_info2/                ament_python package
│       │   ├── robot_info2/robot_info2_node.py
│       │   ├── package.xml, setup.py, setup.cfg, resource/robot_info2
│       │   └── README.md
│       └── robot_info_msgs/            EXTRA only (ament_cmake, same msg/srv + mapping rules)
├── bags/robot_info2.bag/               rosbag recorded from ROS2 (Phase 3)
└── docs/                               diagrams, rqt_graph screenshot, video script
```

The assignment PDF shows two valid structures; this is "Option 1" (the one the
professor calls best practice): reusable game/render code in `src/robot_info/`,
ROS nodes in `scripts/`. Configure `setup.py` + `catkin_python_setup()` correctly.
Package names come from Part II of the assignment (`robot_info`, `robotinfo_msgs`,
`robot_info2`, `robot_info_msgs`). Part I's PDF used `game_pr`/`game_msgs`; Part II
supersedes it. Mention this choice in the README.

## Global rules for all code
- Every node is a separate class in a separate Python file.
- NO global variables. Publishers, subscribers, services, user info, score and
  state live inside the class. Module-level UPPERCASE constants in `config.py`
  are allowed (they are constants, not state).
- Informative logs in every node (`rospy.loginfo` / `logwarn` / `logerr`).
- Clean code: small methods, docstrings, type comments where helpful, no magic
  numbers, English names and comments.
- Each node must also run alone with `rosrun robot_info <node>.py`.

## Messages and services (package `robotinfo_msgs`)
`msg/GameUserMsg.msg`
```
string name
string username
int64 age
```
`srv/GetUserScore.srv`
```
string username
---
int64 score
```
`srv/SetGameDifficulty.srv`
```
string change_difficulty
---
bool success
```

## Communication (final system)
| Kind | Name | Type | From → To |
|---|---|---|---|
| topic | `/user_information` | `robotinfo_msgs/GameUserMsg` | info_user_node → game_node, result_game_node |
| topic | `/keyboard_control` | `std_msgs/String` | control_node → game_node (and → ROS2 through ros1_bridge) |
| topic | `/result_information` | `std_msgs/Int64` | game_node → result_game_node (Part I; keep it) |
| service | `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | client: info_user_node · server: game_node |
| service | `/user_score` | `robotinfo_msgs/GetUserScore` | client: result_game_node · server: game_node |
| params | `user_name`, `change_player_color`, `screen_param` | string / int / string | created and updated by game_node |

Use exactly these topic and service names (global, with leading slash).

## Node specifications

### info_user_node (ROS1)
1. Asks in the terminal, interactively: full name, username, age. Validate:
   name and username not empty, username without spaces, age integer 1–120.
   Re-ask on invalid input with a clear message.
2. Stores them in the class.
3. Publishes one `GameUserMsg` on `/user_information`. Use a latched publisher
   (`latch=True`) so late subscribers also receive it, and log it.
4. Then asks the difficulty (`easy` / `medium` / `hard`, default `medium` on
   empty input) and calls `/difficulty` (wait_for_service with timeout and a
   clear log if game_node is not up). Logs the response (True/False).
5. Stays alive (spin) so the latched message remains available.

### control_node (ROS1) — keyboard only
Responsible ONLY for keyboard input. Publishes `std_msgs/String` on
`/keyboard_control`, values in CAPITAL letters:
- Arrows (and WASD): `UP`, `DOWN`, `LEFT`, `RIGHT`.
- Extra commands (same convention, allowed by the assignment): `START` (Enter /
  Space), `PAUSE` (P), `UPGRADE_1`/`UPGRADE_2`/`UPGRADE_3` (1/2/3), `RESTART` (R),
  `QUIT` (Esc/Q).
Implementation: a small pygame window titled "Rover Control Pad" (about 320×240)
that captures KEYDOWN/KEYUP, draws the 4 arrows lighting up while pressed and
shows the last command sent. While a direction key is held it publishes that
direction at a fixed rate (param `~rate`, default 30 Hz), so movement is smooth;
diagonal = both directions published in the same cycle. One-shot commands
(START, PAUSE…) are published once per key press. Log every one-shot command and
log direction changes (not every repeated message).
Reason for the pad window: a terminal cannot read key releases and has a ~0.5 s
key-repeat delay, which would make the rover jerky. Document this in the README.

### game_node (ROS1) — main node, game logic
A `GameNode` class. Its three phases are separate methods of the class:
`welcome_phase()`, `game_phase()`, `final_phase()` (each self-contained; the main
loop calls the one for the current phase; transitions without global state).
Logs on every transition, exactly including:
"Welcome phase started.", "Game phase started.", "Final phase reached, calculating score."

- Phase 1 — Welcome (`screen_param = "phase1"`): subscribes to
  `/user_information`; while no user has arrived show "Waiting for player
  information…"; when it arrives store it in the class, set param `user_name`, log
  it and show "Hello, <name>!" with username, age, current difficulty and
  "Press ENTER on the control pad to start". Phase 1 → 2 on `START`.
- Phase 2 — Game (`screen_param = "phase2"`): the full Mars Rover game. Movement
  comes ONLY from `/keyboard_control` (no direct keyboard reading in game_node).
  A direction command keeps that direction "held" for a short time (≈0.12 s,
  constant in config) after the last message, then it is released; this plus the
  30 Hz publishing gives smooth control. `PAUSE`, `UPGRADE_n` work as in the
  original game. The HUD shows the phase, player name and difficulty.
- Phase 3 — Final (`screen_param = "phase3"`): when lives reach 0: calculate the
  final score, store it in the class (per username, keep the best) and in the
  high-score file, publish it on `/result_information` (`std_msgs/Int64`), log it,
  and show the final screen (score, username, age, percentage, "Result
  published"). `RESTART` → back to phase 1 with the same player (difficulty can be
  changed again there); `QUIT` → clean shutdown.

Parameters (private to the node, so they appear as `/game_node/<name>` in
`rosparam list`; declare defaults in the launch file):
- `user_name` (string): set when the player info arrives.
- `change_player_color` (int): 1 red, 2 purple, 3 blue; default 2 (purple, the
  original rover). Re-read about once per second during the game, so
  `rosparam set /game_node/change_player_color 3` changes the rover colour live.
  Invalid values → logwarn and keep the current colour.
- `screen_param` (string): `phase1` / `phase2` / `phase3`, updated on every phase
  change.

Services (server):
- `/difficulty` (`SetGameDifficulty`): accepts `easy`, `medium`, `hard`
  (case-insensitive). If the game is in phase1 and the value is valid → change the
  difficulty, return `success=True`; otherwise `False` (log why). Difficulty
  multiplies rock/drone speed and spawn rates (define the multipliers in
  `difficulty.py`, e.g. easy 0.75, medium 1.0, hard 1.3) and is shown on screen.
- `/user_score` (`GetUserScore`): returns the percentage (0–100, int) of that
  user's best final score relative to the all-time high score
  (`round(100 * user_best / high_score)`, 100 if it is the record). Unknown user
  or no finished game yet → `-1` and a logwarn. Document this definition in the
  README.

Threading: rospy callbacks run in other threads. Callbacks only push data into
thread-safe structures (e.g. `queue.Queue` / a lock); the pygame loop in the main
thread consumes them. Never draw from a callback. Use `rospy.is_shutdown()` in
the loop and close pygame cleanly on shutdown.

### result_game_node (ROS1)
1. Subscribes to `/user_information` (stores name/username/age).
2. Subscribes to `/result_information` (final score).
3. When a score arrives: prints a clear final message box in the terminal with
   username and final score; then, as a service client, calls `/user_score` with
   the username and prints the percentage received. Handles game restarts (new
   result each game).

### Launcher
`robot_info/launch/robot_info.launch` starts all ROS1 nodes of the full game:
game_node, control_node, result_game_node with `output="screen"`, and
info_user_node in its own terminal (`launch-prefix="xterm -hold -e"`, because
roslaunch nodes have no stdin; install `xterm` if missing). Args for the
parameters (e.g. `player_color`, default 2) passed to game_node.

### ROS2 part (Foxy)
- Install ROS2 Foxy (apt, desktop or ros-base) and `ros-foxy-ros1-bridge`
  (binary) on Ubuntu 20.04, following the course practice 10 (ROS2_FOXY_INSTALL).
- Package `robot_info2` (ament_python) with the listener node
  `robot_info2/robot_info2_node.py` (entry point `robot_info2_node`, node name
  `info_ros2_node`): subscribes to `/keyboard_control` (`std_msgs/msg/String`) and
  logs each command (and a count of commands per direction every few seconds).
- Bridge: `ros2 run ros1_bridge dynamic_bridge --bridge-all-topics` in a terminal
  where Noetic is sourced first, then Foxy (roscore running).
- Record from ROS2: `ros2 bag record -o robot_info2.bag /keyboard_control`
  (Foxy creates a folder with that name containing the .db3 and metadata.yaml).
  Copy it to `bags/` in the repo.

### EXTRA (+1 pt): bridge the custom msg and srv
- ROS2 package `robot_info_msgs` (ament_cmake + rosidl) with the same
  `GameUserMsg.msg`, `GetUserScore.srv`, `SetGameDifficulty.srv`.
- Because the ROS1 package is `robotinfo_msgs` and the ROS2 one is
  `robot_info_msgs`, add a `mapping_rules.yaml` (package-level rule:
  `ros1_package_name: 'robotinfo_msgs'`, `ros2_package_name: 'robot_info_msgs'`)
  and export it in `package.xml`
  (`<export><build_type>ament_cmake</build_type><ros1_bridge mapping_rules="mapping_rules.yaml"/></export>`),
  installing the yaml in the package share directory.
- Build `ros1_bridge` FROM SOURCE in a separate workspace (`~/bridge_ws`, not in
  the repo, but document the exact steps): source Noetic + `ros1_ws/devel`,
  then Foxy + `ros2_ws/install`, then
  `colcon build --symlink-install --packages-select ros1_bridge --cmake-force-configure`.
  It is slow and memory-hungry in WSL: use `MAKEFLAGS=-j1` /
  `--parallel-workers 1` if it gets killed.
- Check with `ros2 run ros1_bridge dynamic_bridge --print-pairs | grep robot`.
- Prove it works: `ros2 topic echo /user_information` shows the player data, and
  `ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: '...'}"`
  answers from ROS1. Optionally extend `robot_info2_node` to also log
  `/user_information` when the extra is available (must still run without it).

## Documentation (README.md at repo root + short README per package)
- Overview of the game and of the ROS architecture, with a Mermaid diagram of
  nodes/topics/services/params and an `rqt_graph` screenshot in `docs/`.
- Dependencies and installation (Noetic, Foxy, ros1_bridge, pygame, xterm) with
  exact commands.
- Build commands for both workspaces.
- How to run: each node individually (`rosrun`, one terminal each, in order) AND
  with the launcher; bridge + ROS2 listener + rosbag; extra.
- Tables of topics, services (with the percentage definition), parameters
  (with live `rosparam set` example), keyboard commands.
- Useful checks: `rostopic echo`, `rosservice call /difficulty ...`,
  `rosparam get /game_node/screen_param`, `ros2 bag info`.
- Design decisions: Option 1 structure, package names (Part II supersedes Part I),
  control pad window, threading, percentage definition.
- Credits: group members; note that AI tools were used (allowed in the course).

## Verification (run after each phase; report results to the user)
- `catkin_make` with no errors; `rospack find robot_info`; `rosmsg show robotinfo_msgs/GameUserMsg`;
  `rossrv show robotinfo_msgs/GetUserScore`.
- Headless checks you can do yourself without the user: start nodes, publish a
  fake `GameUserMsg` with `rostopic pub`, send `START` and directions with
  `rostopic pub /keyboard_control std_msgs/String`, `rosservice call /difficulty`
  in phase1 (True) and phase2 (False), `rosparam get` the 3 params, check
  `/result_information` and `/user_score`. Add a small test script
  (`robot_info/test/` or `scripts/selftest.sh`) that does this.
- pygame windows open on WSLg; if a check needs a human playing, say exactly
  what the user must do.

## Phases (one per session)
1. Setup + Part I (topics + custom message, all 4 nodes, game split into Option 1 structure).
2. Part II (services, parameters, launcher).
3. ROS2 Foxy + ros1_bridge binary + robot_info2 listener + rosbag.
4. EXTRA: ros1_bridge from source for custom msg/srv.
5. Documentation, rqt_graph, final checks, video script, push.
At the end of each phase: run the verification, commit on `ROS`, push, and
give the user a short summary: what works, what they must test by hand.

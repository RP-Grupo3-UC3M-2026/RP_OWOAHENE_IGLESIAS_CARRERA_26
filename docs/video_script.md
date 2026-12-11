# Video script (3–4 minutes)

Goal: show **every requirement of the assignment explicitly**, in the order Part I → Part II →
ROS2 bridge + rosbag → EXTRA. Every step says what to **show** (on screen), what to **do** (keys or
commands) and what to **say** (narration, short sentences).

## Before recording (not in the video)

1. Build everything (README section 5): `ros1_ws`, `ros2_ws` and `~/bridge_ws`.
2. Close every ROS process (no `roscore` running) and every old xterm.
3. Optional: `rm ~/.ros/mars_rover_highscore.txt` so the first game is the record (`/user_score` = 100).
   If you keep it, the percentage will be below 100, which also proves the definition.
4. Screen recorder: **OBS Studio** (Display Capture) or the Windows *Snipping Tool → Record*. The
   Xbox Game Bar (Win+Alt+R) records only one window, so do not use it.
5. Open in VS Code (to show briefly): `README.md`, the tree of `ros1_ws/src/robot_info`, `game_node.py`.
6. Decide the player: name **Alejandro Carrera**, username **alex**, age **21** (any data works; use the
   same username in the service calls below).
7. Bigger fonts for the video: `FONT_SIZE=12 bash scripts/video_demo.sh` (default 10).

Windows opened by `scripts/video_demo.sh` (titles start with `DEMO`):

| # | Window | Environment | Runs |
|---|---|---|---|
| 1 | `1 roscore [ROS1]` | Noetic | `roscore` |
| 2 | `2 ros1_bridge [ROS1+ROS2]` | Noetic + ros1_ws → Foxy + ros2_ws → bridge_ws | `ros2 run ros1_bridge dynamic_bridge --bridge-all-topics` |
| 3 | `3 info_ros2_node [ROS2]` | Foxy + ros2_ws | `ros2 run robot_info2 robot_info2_node` |
| 4 | `4 ros2 bag record [ROS2]` | Foxy + ros2_ws | `ros2 bag record -o robot_info2.bag /keyboard_control` (in `~/video_bags/<date>/`) |
| 5 | `5 ros2 topic echo [ROS2]` | Foxy + ros2_ws | `ros2 topic echo /user_information` |
| 6 | `6 ROS1 commands` | Noetic + ros1_ws | free (rosparam / rosservice) |
| 7 | `7 ROS2 commands` | Foxy + ros2_ws | free (ros2 service call / ros2 bag info) |
| 8 | `8 roslaunch robot_info [ROS1]` | Noetic + ros1_ws | `roslaunch robot_info robot_info.launch` |
| + | `Mars Rover - player information` | (opened by the launch file) | `info_user_node` |
| + | `Mars Rover - game_node`, `Rover Control Pad` | (opened by the launch file) | game and control pad |

---

## Timeline

### 0:00 – 0:20 · Introduction and structure

- **Show:** the GitHub repo (organization `RP-Grupo3-UC3M-2026`, branch `ROS`), then in VS Code the
  README architecture diagram and the tree `ros1_ws/src/robot_info/{scripts,src/robot_info,launch}`.
- **Say:** "We are Group 3. This is our Mars Rover game from the first assignment, now split into ROS
  nodes. We used the Option 1 structure: the game logic, the renderer and the configuration are a Python
  package in `src/robot_info`, installed with `catkin_python_setup`, and the four nodes in `scripts` are
  thin classes. There are no global variables: everything lives inside each node class."

### 0:20 – 0:35 · Start everything

- **Do:** in a normal terminal: `bash scripts/video_demo.sh`.
- **Show:** the windows opening one by one; point at the command printed in each one.
- **Say:** "This script opens every terminal in order with the right environment: roscore, the
  ros1_bridge built from source, the ROS2 listener, the rosbag recorder, a ROS2 echo of the custom
  message, two terminals for commands, and finally our launch file, which starts game_node,
  control_node and result_game_node and opens info_user_node in its own xterm, because roslaunch nodes
  have no keyboard input."

### 0:35 – 1:05 · Part I — info_user_node, custom message, welcome phase

- **Show:** the game window: *"Waiting for player information…"*. Window 8: log `Welcome phase started.`
- **Do:** in the `Mars Rover - player information` xterm type: name `Alejandro Carrera`, username
  `alex smith` (rejected: spaces), `alex`, age `abc` (rejected), `21`, difficulty `hard`.
- **Show:** the validation messages; the log `Player information published on /user_information`; the
  log `/difficulty 'hard' -> success: True`; the game window now says **"Hello, Alejandro Carrera!"**
  with username, age, difficulty *hard* and "Press ENTER on the control pad to start".
- **Say:** "info_user_node validates the input, stores it in its class and publishes our custom message
  GameUserMsg on /user_information, latched. Then it calls the /difficulty service: game_node answers
  True because we are in phase 1."
- **Show (EXTRA, same moment):** window 5 shows the message as `robot_info_msgs/msg/GameUserMsg`
  (name / username / age) and window 3 logs `Player information from ROS1: …`.
- **Say:** "And here the same custom message already arrived in ROS2 through the bridge — that is the
  extra part; we come back to it later."

### 1:05 – 1:25 · Part II — parameters and /difficulty in phase 1

- **Do (window 6):**
  ```bash
  rosparam list | grep game_node
  rosparam get /game_node/user_name          # alex
  rosparam get /game_node/screen_param       # phase1
  rosservice call /difficulty "change_difficulty: 'medium'"   # success: True
  ```
- **Say:** "game_node owns three parameters: user_name, set when the player arrives, screen_param with
  the current phase, and change_player_color. In phase 1 the difficulty can still be changed."

### 1:25 – 2:15 · Part I/II — control pad, game phase, live parameter, ROS2 listener

- **Do:** click the **Rover Control Pad** window and press **Enter**.
- **Show:** window 8 logs `Game phase started.`; the game starts; the HUD shows phase, player and difficulty.
- **Do:** move with the arrows (also a diagonal); show the pad arrows lighting up and "Last command".
- **Say:** "control_node is the only node that reads the keyboard. It publishes UP, DOWN, LEFT and RIGHT
  on /keyboard_control at 30 Hz while a key is held, and one-shot commands like START or PAUSE. We use a
  small window because a terminal cannot detect key releases, so the rover would move in jerks."
- **Show:** window 3 (ROS2) logging `Direction received: LEFT` … and the `Summary:` line with the count per
  direction; window 4 recording.
- **Say:** "Through the bridge the same commands arrive in ROS2: our robot_info2 node logs each one and
  counts them per direction, and ros2 bag is recording the topic."
- **Do (window 6):**
  ```bash
  rosparam get /game_node/screen_param                 # phase2
  rosservice call /difficulty "change_difficulty: 'easy'"   # success: False (window 8 logs why)
  rosparam set /game_node/change_player_color 3        # rover turns BLUE live
  rosparam set /game_node/change_player_color 1        # RED
  ```
- **Say:** "In phase 2 the difficulty service answers False. The colour parameter is re-read every
  second, so the rover changes colour while we play."
- **Do:** press **P** (pause) and **P** again; when a level up shows the upgrade cards, press **1**.
- **Say (short):** "All the features of the original game are still here: golden samples, combo, near
  misses, power-ups, drones, events and upgrades."

### 2:15 – 2:50 · Part I/II — final phase, result node, /user_score

- **Do:** drive into the rocks to lose the 3 lives quickly.
- **Show:** window 8: `Final phase reached, calculating score.`, then `result_game_node`'s box
  (`MARS ROVER - GAME 1 FINISHED / Player: alex / Final score: …`) and
  `Best score of 'alex' = …% of the all-time high score.`; the final screen with score, username, age,
  percentage and "Result published on /result_information".
- **Say:** "When the lives reach zero, game_node calculates the score, publishes it on
  /result_information, and result_game_node prints it and calls the /user_score service, which returns
  the user's best score as a percentage of the all-time high score."
- **Do (window 6):**
  ```bash
  rosparam get /game_node/screen_param                       # phase3
  rosservice call /user_score "username: 'alex'"             # score: 100 (or the %)
  rosservice call /user_score "username: 'nobody'"           # score: -1
  ```

### 2:50 – 3:25 · EXTRA — services from ROS2 through the source-built bridge

- **Do (window 7):**
  ```bash
  ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: 'alex'}"
  ```
- **Show:** the answer from ROS1 (`score=…`).
- **Do:** press **R** on the control pad (window 8: `Welcome phase started.` again; same player).
  ```bash
  ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'hard'}"   # success=True
  ```
- **Show:** the game window shows difficulty *hard*.
- **Say:** "For the extra we created the ROS2 package robot_info_msgs with the same message and services,
  a mapping rule because the ROS1 package is called robotinfo_msgs, and we compiled ros1_bridge from
  source. Now the custom message and both services work from ROS2."
- **Optional (window 2, 3 s):** show the bridge log line
  `Passing message from ROS 1 robotinfo_msgs/GameUserMsg to ROS 2 robot_info_msgs/msg/GameUserMsg`.

### 3:25 – 3:50 · ROS2 rosbag and graph

- **Do:** Ctrl+C in window 4, then in window 7:
  ```bash
  ros2 bag info ~/video_bags/<date>/robot_info2.bag     # the path is printed in window 4
  ```
- **Show:** `Topic: /keyboard_control | Type: std_msgs/msg/String | Count: …`.
- **Do (window 6):** `rqt_graph` → show the graph for 3 s, close it.
- **Say:** "The bag recorded from ROS2 is in the repository under bags/. This is the node graph."

### 3:50 – 4:00 · Closing

- **Do:** press **Q** on the control pad (final/welcome screen) → everything launched stops.
- **Say:** "Everything is documented in the README, with three automatic tests for ROS1, the bridge and
  the extra. Thank you."
- **After recording:** `bash scripts/video_demo.sh --stop` closes the remaining windows.

---

## Requirement checklist (tick while recording)

| Requirement | Where in the video |
|---|---|
| 4 nodes, each a class in its own file, no globals | 0:00 |
| info_user_node asks data, validates, publishes `GameUserMsg` on `/user_information` | 0:35 |
| Custom message `robotinfo_msgs/GameUserMsg` | 0:35 (window 8 logs + window 5) |
| control_node publishes `UP/DOWN/LEFT/RIGHT` (capitals) on `/keyboard_control` | 1:25 |
| game_node phases + exact logs (`Welcome phase started.`, `Game phase started.`, `Final phase reached, calculating score.`) | 0:35, 1:25, 2:15 |
| Score published on `/result_information`, result_game_node shows it | 2:15 |
| `/difficulty` service: True in phase1, False otherwise | 0:35, 1:05, 1:25, 2:50 |
| `/user_score` service: percentage, -1 unknown | 2:15 |
| Parameters `user_name`, `change_player_color` (live), `screen_param` | 1:05, 1:25, 2:15 |
| Launch file (info_user_node in xterm) | 0:20 |
| ros1_bridge + `robot_info2` listener on `/keyboard_control` | 1:25 |
| `ros2 bag record` + `ros2 bag info` | 1:25, 3:25 |
| EXTRA: custom msg in ROS2 (`ros2 topic echo /user_information`) | 0:35 |
| EXTRA: services called from ROS2 | 2:50 |

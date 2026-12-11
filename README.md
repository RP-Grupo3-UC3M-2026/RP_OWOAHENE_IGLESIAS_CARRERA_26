# Mars Rover on ROS — Robot Programming final assignment (Group 3, UC3M)

**Authors (Group 3):** Godfred Owoahene Ampim · Alberto Iglesias Gallego · Alejandro Carrera Pérez
**Course:** Robot Programming, 3rd year Robotics Engineering, Universidad Carlos III de Madrid (2026)
**Repository:** <https://github.com/RP-Grupo3-UC3M-2026/RP_OWOAHENE_IGLESIAS_CARRERA_26> (branch `ROS`)

The *Mars Rover* pygame game from our first assignment, rebuilt as a distributed ROS system:

- **Part I (ROS1 Noetic):** four nodes that talk through topics and a custom message: the player data
  is typed in a terminal, the keyboard is read by a separate control pad, the game runs in its own node
  and the final result is shown by a fourth node.
- **Part II (ROS1 Noetic):** two custom services (`/difficulty`, `/user_score`), three parameters
  (`user_name`, `change_player_color` live, `screen_param`) and a launch file for the whole game.
- **ROS2 Foxy part:** `ros1_bridge` forwards `/keyboard_control` to ROS2, where the `robot_info2`
  package listens to it, and the commands are recorded with `ros2 bag`.
- **EXTRA:** the custom message and both services also cross the bridge (ROS2 package
  `robot_info_msgs` + mapping rules + `ros1_bridge` built from source).

![Architecture](docs/architecture.png)

---

## Table of contents

1. [The game](#1-the-game)
2. [ROS architecture](#2-ros-architecture)
3. [Repository layout](#3-repository-layout)
4. [Dependencies and installation](#4-dependencies-and-installation)
5. [Build (the three workspaces)](#5-build-the-three-workspaces)
6. [How to run](#6-how-to-run)
7. [Interfaces: topics, services, parameters, keys](#7-interfaces-topics-services-parameters-keys)
8. [Useful checks](#8-useful-checks)
9. [Automatic tests](#9-automatic-tests)
10. [Design decisions](#10-design-decisions)
11. [Credits](#11-credits)

---

## 1. The game

You drive a rover on the surface of Mars. Collect **samples** to score points while dodging **falling
rocks** and, from level 3, **hunter drones** that chase you. You start with 3 lives; when you lose them
all the game is over.

All the features of the original game are kept:

| Feature | What it does |
|---|---|
| Samples / golden samples | Normal crystals give points; golden ones (15 %) give much more but disappear after 5 s. |
| Combo | Collecting samples in a row (less than 3 s apart) raises a multiplier up to ×5. |
| Near misses | Passing very close to a rock without touching it gives bonus points ("CLOSE!"). |
| Power-ups | **Shield** (absorbs one hit) and **Turbo** (extra speed) appear from time to time. |
| Levels | Every level makes rocks faster and more frequent; drones appear from level 3. |
| Upgrades | Each level up offers 3 cards (Engines, Magnet, Repair, Batteries, Focus, Scanner, up to level 3 each), chosen with keys 1/2/3. |
| Events | From level 4: **Dust storm** (wind pushes the rover) and **Meteor shower**, announced by a warning band. |
| High score | Saved in `~/.ros/mars_rover_highscore.txt` (the ROS home folder). |
| Difficulty (new) | `easy` / `medium` / `hard` multiply rock and drone speed and spawn rate by 0.75 / 1.0 / 1.3. |
| Rover colour (new) | Red, purple (original) or blue, changeable live with a parameter. |

The game window shows three phases:

1. **Welcome (`phase1`)** — "Waiting for player information…" until the player data arrives, then
   "Hello, *name*!" with username, age, difficulty and "Press ENTER on the control pad to start".
2. **Game (`phase2`)** — the full game. The HUD shows the phase, the player and the difficulty.
3. **Final (`phase3`)** — final score, username, age, percentage of the record and
   "Result published on /result_information". `R` restarts (same player), `Esc`/`Q` quits.

---

## 2. ROS architecture

```mermaid
flowchart LR
  subgraph ROS1["ROS1 Noetic (ros1_ws)"]
    IU([info_user_node])
    CN([control_node])
    GN([game_node])
    RG([result_game_node])
    UI[/"/user_information<br/>robotinfo_msgs/GameUserMsg"/]
    KC[/"/keyboard_control<br/>std_msgs/String"/]
    RI[/"/result_information<br/>std_msgs/Int64"/]
    DIF{{"/difficulty<br/>SetGameDifficulty"}}
    US{{"/user_score<br/>GetUserScore"}}
    P[("params<br/>/game_node/user_name<br/>/game_node/change_player_color<br/>/game_node/screen_param")]
    IU --> UI --> GN
    UI --> RG
    CN --> KC --> GN
    GN --> RI --> RG
    IU -. client .-> DIF -. server .-> GN
    RG -. client .-> US -. server .-> GN
    GN -. set / read .-> P
  end
  BR[["ros1_bridge<br/>dynamic_bridge"]]
  subgraph ROS2["ROS2 Foxy (ros2_ws)"]
    KC2[/"/keyboard_control<br/>std_msgs/msg/String"/]
    UI2[/"/user_information<br/>robot_info_msgs/msg/GameUserMsg (EXTRA)"/]
    R2([info_ros2_node])
    BAG[("ros2 bag record<br/>bags/robot_info2.bag")]
    SRV2{{"/difficulty, /user_score<br/>robot_info_msgs/srv (EXTRA)"}}
  end
  KC --> BR --> KC2 --> R2
  KC2 --> BAG
  UI -.-> BR -.-> UI2 -.-> R2
  SRV2 -. forwarded to game_node .-> BR
```

The same graph as drawn by `rqt_graph` on the running system (ROS1 side; `/ros_bridge` is the bridge),
generated with `scripts/generate_rqt_graph.sh`:

![rqt_graph](docs/rqt_graph.png)

### The nodes

| Node | Package / file | Role |
|---|---|---|
| `info_user_node` | `robot_info/scripts/info_user_node.py` | Asks full name, username and age in the terminal (validated, re-asks on bad input), publishes one **latched** `GameUserMsg` on `/user_information`, asks the difficulty (`easy`/`medium`/`hard`, Enter = `medium`) and calls `/difficulty`. Stays alive and lets you choose a new difficulty for the next game. |
| `control_node` | `robot_info/scripts/control_node.py` | The **only** node that reads the keyboard. A small pygame window, *Rover Control Pad*, shows 4 arrows that light up and the last command. Held directions are published at `~rate` Hz (30 by default; diagonal = two directions in the same cycle); one-shot commands once per key press. |
| `game_node` | `robot_info/scripts/game_node.py` | The game. Class `GameNode` with one method per phase: `welcome_phase()`, `game_phase()`, `final_phase()`. Moved **only** by `/keyboard_control`. Server of `/difficulty` and `/user_score`; owner of the three parameters; publishes the final score on `/result_information`. |
| `result_game_node` | `robot_info/scripts/result_game_node.py` | Stores the player from `/user_information`; when a score arrives on `/result_information` prints a result box and asks `/user_score` for the percentage. Works for any number of games (restarts). |
| `info_ros2_node` | `robot_info2/robot_info2/robot_info2_node.py` (executable `robot_info2_node`) | ROS2 listener: logs every command bridged from `/keyboard_control` and a per-direction count every `summary_period` s (5 by default). With the EXTRA it also logs `/user_information`. |

Exact log lines of the phase transitions of `game_node`:
`Welcome phase started.` · `Game phase started.` · `Final phase reached, calculating score.`

---

## 3. Repository layout

```
RP_OWOAHENE_IGLESIAS_CARRERA_26/            (branch ROS)
├── README.md                     this file
├── CLAUDE.md                     design document used during development
├── ros1_ws/src/                  catkin workspace (ROS1 Noetic)
│   ├── robotinfo_msgs/           msg/GameUserMsg.msg, srv/GetUserScore.srv, srv/SetGameDifficulty.srv
│   └── robot_info/               the game package
│       ├── scripts/              the 4 ROS nodes (thin: create the node class and run it)
│       ├── src/robot_info/       importable Python package: config.py (constants), game_logic.py
│       │                         (GameState + rules, no ROS, no drawing), renderer.py (all drawing),
│       │                         difficulty.py, pending_call.py (service hand-off to the main thread)
│       ├── launch/robot_info.launch
│       ├── test/                 selftest.sh (ROS1 headless test) + test_game_logic.py (unit tests)
│       └── setup.py, CMakeLists.txt (catkin_python_setup), package.xml, README.md
├── ros2_ws/src/                  colcon workspace (ROS2 Foxy)
│   ├── robot_info2/              ament_python listener package (+ test/bridge_selftest.sh)
│   └── robot_info_msgs/          EXTRA: ament_cmake twin of robotinfo_msgs + mapping_rules.yaml
│                                 (+ test/extra_selftest.sh)
├── bags/robot_info2.bag/         rosbag recorded from ROS2 (metadata.yaml + .db3)
├── scripts/                      video_demo.sh (opens every demo terminal), generate_rqt_graph.sh
└── docs/                         architecture.dot/.png, rqt_graph.dot/.png, video_script.md
```

Every package has its own short README: [robot_info](ros1_ws/src/robot_info/README.md),
[robotinfo_msgs](ros1_ws/src/robotinfo_msgs/README.md), [robot_info2](ros2_ws/src/robot_info2/README.md),
[robot_info_msgs](ros2_ws/src/robot_info_msgs/README.md).

---

## 4. Dependencies and installation

Tested on **Ubuntu 20.04 (WSL2 on Windows 11, GUI through WSLg)** with Python 3.8.

| Dependency | Version | Used for |
|---|---|---|
| ROS1 Noetic (`ros-noetic-desktop-full`) | 1.5 | Parts I and II |
| ROS2 Foxy (`ros-foxy-ros-base`, or `ros-foxy-desktop`) | 0.9 | ROS2 part |
| `ros-foxy-ros1-bridge` (binary) | 0.9.7 | bridging `std_msgs` topics |
| `ros1_bridge` built from source | branch `foxy` | EXTRA (custom msg/srv) |
| `ros-foxy-ros2bag`, `ros-foxy-rosbag2-storage-default-plugins` | 0.3 | `ros2 bag` |
| `python3-colcon-common-extensions` | — | building ROS2 workspaces |
| pygame **≥ 2.0** (pip) | 2.6.1 | game and control pad windows |
| `xterm` | — | terminal of `info_user_node` in the launch file, demo script |
| `graphviz` (optional) | — | regenerating the diagrams in `docs/` |

### 4.1 ROS1 Noetic

```bash
sudo sh -c 'echo "deb http://packages.ros.org/ros/ubuntu $(lsb_release -sc) main" > /etc/apt/sources.list.d/ros-latest.list'
sudo apt install -y curl
curl -s https://raw.githubusercontent.com/ros/rosdistro/master/ros.asc | sudo apt-key add -
sudo apt update
sudo apt install -y ros-noetic-desktop-full python3-rosdep python3-catkin-tools
```

### 4.2 ROS2 Foxy, ros1_bridge (binary) and ros2 bag

```bash
sudo apt install -y software-properties-common curl gnupg lsb-release
sudo add-apt-repository universe
sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(lsb_release -cs) main" \
  | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
sudo apt update
sudo apt install -y ros-foxy-ros-base ros-foxy-ros1-bridge ros-foxy-ros2bag \
  ros-foxy-rosbag2-storage-default-plugins python3-colcon-common-extensions
```

> **Never put `source /opt/ros/foxy/setup.bash` in `~/.bashrc`.** ROS1 and ROS2 are sourced only in
> the terminals that need them. If your `~/.bashrc` already sources Noetic, open the ROS2 terminals
> as a *clean shell* so the two distributions do not mix:
> `env -i HOME=$HOME TERM=$TERM DISPLAY=$DISPLAY WAYLAND_DISPLAY=$WAYLAND_DISPLAY XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR bash --norc`

### 4.3 pygame, xterm, graphviz, git

```bash
sudo apt install -y python3-pip xterm graphviz git
pip3 install --user "pygame>=2.0"     # Ubuntu 20.04's python3-pygame is 1.9, too old
```

### 4.4 Get the code

```bash
git clone -b ROS https://github.com/RP-Grupo3-UC3M-2026/RP_OWOAHENE_IGLESIAS_CARRERA_26.git ~/RP_OWOAHENE_IGLESIAS_CARRERA_26
export REPO=~/RP_OWOAHENE_IGLESIAS_CARRERA_26        # used in the commands below
```

---

## 5. Build (the three workspaces)

Each workspace is built in its **own** terminal with only its own ROS distribution sourced.

### 5.1 `ros1_ws` (ROS1 Noetic) — Parts I and II

```bash
source /opt/ros/noetic/setup.bash
cd $REPO/ros1_ws && catkin_make
source devel/setup.bash
rospack find robot_info                 # -> $REPO/ros1_ws/src/robot_info
rosmsg show robotinfo_msgs/GameUserMsg  # string name / string username / int64 age
rossrv show robotinfo_msgs/GetUserScore
rossrv show robotinfo_msgs/SetGameDifficulty
```

### 5.2 `ros2_ws` (ROS2 Foxy) — ROS2 part and EXTRA messages

```bash
# new terminal, ROS1 NOT sourced (clean shell, see 4.2)
source /opt/ros/foxy/setup.bash
cd $REPO/ros2_ws && colcon build --symlink-install
source install/setup.bash
ros2 pkg executables robot_info2               # robot_info2 robot_info2_node
ros2 interface show robot_info_msgs/msg/GameUserMsg
```

### 5.3 `~/bridge_ws` — ros1_bridge from source (EXTRA only)

The binary bridge only knows the message types that existed when it was compiled, so our custom
`robotinfo_msgs` ↔ `robot_info_msgs` types need a bridge **compiled with both packages sourced**. It is
built in its own workspace, outside the repository (needs 5.1 and 5.2 done first):

```bash
mkdir -p ~/bridge_ws/src && cd ~/bridge_ws/src
git clone -b foxy https://github.com/ros2/ros1_bridge.git

# NEW clean terminal, in this exact order: ROS1 first, then ROS2
source /opt/ros/noetic/setup.bash
source $REPO/ros1_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source $REPO/ros2_ws/install/local_setup.bash
cd ~/bridge_ws
export MAKEFLAGS=-j1          # WSL runs out of memory with parallel jobs
colcon build --symlink-install --packages-select ros1_bridge --cmake-force-configure \
  --parallel-workers 1 --event-handlers console_direct+
```

With `-j1` it takes ~27 min on our machine and less than 2 GB of RAM (`MAKEFLAGS=-j4`: ~22 min with
16 GB of RAM; if you see `c++: fatal error: Killed signal terminated program cc1plus`, go back to `-j1`).
Check the pairs (same terminal, after `source ~/bridge_ws/install/local_setup.bash`):

```bash
ros2 run ros1_bridge dynamic_bridge --print-pairs | grep robot
#  - 'robot_info_msgs/msg/GameUserMsg' (ROS 2) <=> 'robotinfo_msgs/GameUserMsg' (ROS 1)
#  - 'robot_info_msgs/srv/GetUserScore' (ROS 2) <=> 'robotinfo_msgs/GetUserScore' (ROS 1)
#  - 'robot_info_msgs/srv/SetGameDifficulty' (ROS 2) <=> 'robotinfo_msgs/SetGameDifficulty' (ROS 1)
```

### Environments used in section 6

| Short name | Commands to type in a new (clean) terminal |
|---|---|
| **ROS1** | `source /opt/ros/noetic/setup.bash && source $REPO/ros1_ws/devel/setup.bash` |
| **ROS2** | `source /opt/ros/foxy/setup.bash && source $REPO/ros2_ws/install/setup.bash` |
| **BRIDGE (binary)** | `source /opt/ros/noetic/setup.bash && source /opt/ros/foxy/setup.bash` |
| **BRIDGE (source, EXTRA)** | ROS1 line, then ROS2 line, then `source ~/bridge_ws/install/local_setup.bash` |

---

## 6. How to run

### 6.1 Each node individually (Part I + II), one terminal each, in this order

| Terminal | Env | Command |
|---|---|---|
| T1 | ROS1 | `roscore` |
| T2 | ROS1 | `rosrun robot_info game_node.py` — game window, "Waiting for player information…" |
| T3 | ROS1 | `rosrun robot_info result_game_node.py` |
| T4 | ROS1 | `rosrun robot_info control_node.py` — *Rover Control Pad* window |
| T5 | ROS1 | `rosrun robot_info info_user_node.py` — type name, username, age and difficulty |

Then click on the **Rover Control Pad** window (it must have the focus) and press **Enter** to start.
Every node also starts alone: e.g. `game_node` waits for a player, `result_game_node` waits for a score.
Options: `rosrun robot_info control_node.py _rate:=60`, `rosrun robot_info game_node.py _change_player_color:=3`.

### 6.2 With the launcher

```bash
# ROS1 env
roslaunch robot_info robot_info.launch                    # purple rover
roslaunch robot_info robot_info.launch player_color:=3    # blue rover (args: player_color, control_rate)
```

It starts `game_node`, `control_node` and `result_game_node` (output in this terminal) and opens an
**xterm** for `info_user_node`, because nodes started by `roslaunch` have no stdin. Closing the game
(`Q`/`Esc` on the final screen, or the window) stops everything (`game_node` is `required`).

### 6.3 ROS2: bridge + listener + rosbag

| Terminal | Env | Command |
|---|---|---|
| T1 | ROS1 | `roscore` |
| T2 | BRIDGE | `ros2 run ros1_bridge dynamic_bridge --bridge-all-topics` |
| T3 | ROS2 | `ros2 run robot_info2 robot_info2_node` (optional `--ros-args -p summary_period:=2.0`) |
| T4 | ROS2 | `ros2 bag record -o robot_info2.bag /keyboard_control` (Ctrl+C to stop) |
| T5 | ROS1 | `roslaunch robot_info robot_info.launch` (or the nodes of 6.1) |

Play: T3 logs `[#n] Direction received: LEFT`, `[#n] Command received: START` and a summary
`Summary: N messages | UP=…, DOWN=…, LEFT=…, RIGHT=… | other commands=…`. After Ctrl+C in T4:

```bash
ros2 bag info robot_info2.bag          # Topic: /keyboard_control | Type: std_msgs/msg/String | Count: …
ros2 bag play robot_info2.bag          # replays the commands (T3 logs them again)
```

The bag we recorded is in [`bags/robot_info2.bag`](bags/robot_info2.bag) (157 messages: START, the 4
directions held at 30 Hz, a diagonal, PAUSE, UPGRADE_1): `ros2 bag info $REPO/bags/robot_info2.bag`.

### 6.4 EXTRA: custom message and services through the bridge

Same as 6.3 but T2 uses the **BRIDGE (source)** environment. Also open:

| Terminal | Env | Command |
|---|---|---|
| T6 | ROS2 | `ros2 topic echo /user_information` |
| T7 | ROS2 | service calls below |

When the player data is typed in `info_user_node`, T6 shows it with the ROS2 type
`robot_info_msgs/msg/GameUserMsg` and T3 logs `Player information from ROS1: name='…', username='…', age=…`.
The ROS1 services are answered from ROS2:

```bash
ros2 service list | grep -E "difficulty|user_score"
ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'hard'}"  # phase1 -> success=True
ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: 'alex'}"              # % or -1
```

### 6.5 Everything at once (demo script)

`bash scripts/video_demo.sh` opens one titled xterm per terminal of the full demo, in order and each
with its own environment (roscore → bridge (source) → info_ros2_node → ros2 bag record →
`ros2 topic echo /user_information` → two free terminals for ROS1/ROS2 commands → `roslaunch`).
The command of each window is printed before it runs; when it ends (Ctrl+C) the window stays open
with the same environment. See [docs/video_script.md](docs/video_script.md).

---

## 7. Interfaces: topics, services, parameters, keys

### Messages (`robotinfo_msgs` in ROS1, `robot_info_msgs` in ROS2)

| File | Definition |
|---|---|
| `msg/GameUserMsg.msg` | `string name` · `string username` · `int64 age` |
| `srv/GetUserScore.srv` | `string username` → `int64 score` |
| `srv/SetGameDifficulty.srv` | `string change_difficulty` → `bool success` |

### Topics

| Topic | Type | Publisher → Subscribers | Notes |
|---|---|---|---|
| `/user_information` | `robotinfo_msgs/GameUserMsg` | `info_user_node` → `game_node`, `result_game_node` (+ bridge) | latched: late subscribers also get it |
| `/keyboard_control` | `std_msgs/String` | `control_node` → `game_node` (+ bridge → `info_ros2_node`, rosbag) | capital letters, see keys table |
| `/result_information` | `std_msgs/Int64` | `game_node` → `result_game_node` | final score of each game |

### Services (server: `game_node`)

| Service | Type | Client | Behaviour |
|---|---|---|---|
| `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | `info_user_node` | `easy`, `medium`, `hard` (any case). `success=True` only if the game is in **phase1** and the value is valid; otherwise `False` and a warning with the reason. |
| `/user_score` | `robotinfo_msgs/GetUserScore` | `result_game_node` | Percentage of the **user's best final score** relative to the **all-time high score**: `round(100 · user_best / high_score)`, 100 if the user holds the record. `-1` (and a warning) if the user is unknown or has not finished a game yet. |

The best score of every username is kept in `game_node` while it runs; the all-time high score is also
saved in `~/.ros/mars_rover_highscore.txt`, so a percentage can be below 100 even in the first session.

### Parameters (private to `game_node`, defaults in the launch file)

| Parameter | Type | Values | Meaning |
|---|---|---|---|
| `/game_node/user_name` | string | username | Set when the player data arrives. |
| `/game_node/change_player_color` | int | 1 red, 2 purple (default), 3 blue | Re-read every second: changes the rover colour **live**. Invalid values → warning, colour kept. |
| `/game_node/screen_param` | string | `phase1`, `phase2`, `phase3` | Updated on every phase change. |

```bash
rosparam list | grep game_node
rosparam get /game_node/screen_param
rosparam set /game_node/change_player_color 3      # the rover turns blue within 1 s
rosparam set /game_node/change_player_color 1      # red
```

### Keyboard (focus on the *Rover Control Pad* window)

| Key | Command on `/keyboard_control` | Effect |
|---|---|---|
| ↑ ↓ ← → or W S A D | `UP` `DOWN` `LEFT` `RIGHT` | Move (30 Hz while held; two keys = diagonal) |
| Enter / Space | `START` | Start the game (phase1 → phase2) |
| P | `PAUSE` | Pause / resume |
| 1 / 2 / 3 | `UPGRADE_1` / `UPGRADE_2` / `UPGRADE_3` | Choose an upgrade card |
| R | `RESTART` | Final screen → welcome screen (same player; difficulty can change) |
| Esc / Q | `QUIT` | Pause during the game; quit on the welcome/final screens |

---

## 8. Useful checks

```bash
# ROS1
rosnode list                                  # /control_node /game_node /info_user_node /result_game_node
rostopic echo /user_information               # player data (latched)
rostopic echo /keyboard_control               # commands while you play
rostopic echo /result_information             # final score
rostopic hz /keyboard_control                 # ~30 Hz while a direction is held
rosservice call /difficulty "change_difficulty: 'easy'"   # True in phase1, False in phase2/3
rosservice call /user_score "username: 'alex'"            # percentage, or -1
rosparam get /game_node/screen_param
rosparam get /game_node/user_name
rosparam set /game_node/change_player_color 3
rostopic pub -1 /keyboard_control std_msgs/String "data: 'START'"   # play without the pad
rqt_graph

# ROS2
ros2 node list                                # /info_ros2_node /ros_bridge
ros2 topic list
ros2 topic echo /keyboard_control
ros2 bag info $REPO/bags/robot_info2.bag
```

---

## 9. Automatic tests

Three headless scripts (no windows, no human: SDL dummy driver; each process in a clean environment):

| Script | Checks | Time |
|---|---|---|
| `ros1_ws/src/robot_info/test/selftest.sh` | Game-logic unit tests; info_user_node input validation; latched topic; phase logs; `/difficulty` in phase1/2/3; parameters incl. live colour; PAUSE/UPGRADE; one full game; `/result_information`; `/user_score` (100 and -1); RESTART/QUIT; launch file. | ~1-3 min |
| `ros2_ws/src/robot_info2/test/bridge_selftest.sh` | Binary bridge: a game session from ROS1 reaches `info_ros2_node` and `ros2 bag record`; `ros2 bag info`. `--record` overwrites `bags/robot_info2.bag`. | ~40 s |
| `ros2_ws/src/robot_info_msgs/test/extra_selftest.sh` | EXTRA: `--print-pairs`, `/user_information` in ROS2, `/difficulty` and `/user_score` called from ROS2 (one full game). `--quick` skips the game. | ~1-3 min |

```bash
cd $REPO
bash ros1_ws/src/robot_info/test/selftest.sh
bash ros2_ws/src/robot_info2/test/bridge_selftest.sh
bash ros2_ws/src/robot_info_msgs/test/extra_selftest.sh
```

Each prints `[PASS]`/`[FAIL]` per check and `RESULT: N passed, 0 failed`. They start their own
`roscore` if none is running (better: close the game and any other ROS node before running them). The
EXTRA test uses `~/bridge_ws`; for another location run it as `BRIDGE_WS=/path/to/bridge_ws bash …`.

---

## 10. Design decisions

- **"Option 1" package structure** (the one the assignment calls best practice). The reusable code is
  an importable Python package, `robot_info/src/robot_info/`, installed with `setup.py` +
  `catkin_python_setup()`; the executables in `scripts/` are thin ROS nodes. The game is split by
  responsibility: `config.py` (every constant, no magic numbers), `game_logic.py` (`GameState` dataclass
  and update rules, no pygame drawing and no ROS, so it is unit-tested), `renderer.py` (all drawing),
  `difficulty.py`.
- **Package names.** Part I of the assignment used `game_pr`/`game_msgs`; Part II asks for
  `robot_info`, `robotinfo_msgs`, `robot_info2` and `robot_info_msgs`. Part II supersedes Part I, so we
  use the Part II names for the whole project.
- **One class per node, no global variables.** Publishers, subscribers, services, player data and
  scores live inside each node class; module-level names are only UPPERCASE constants.
- **Control pad window instead of a terminal.** A terminal cannot detect key releases and has a ~0.5 s
  key-repeat delay, so a rover driven from it moves in jerks. The *Rover Control Pad* pygame window sees
  KEYDOWN/KEYUP, publishes held directions at 30 Hz and shows what is being sent. `game_node` keeps a
  direction "held" for 0.12 s after its last message (`DIRECTION_HOLD_SECONDS`), so movement is smooth
  and stops as soon as the key is released. `game_node` never reads the keyboard.
- **Threading.** rospy runs callbacks in other threads, but pygame and the game state belong to the main
  thread. Topic callbacks only put data into `queue.Queue`s. Service callbacks wrap the request in a
  `PendingCall` (a queue item with a `threading.Event`), wait up to 2 s, and the main loop answers it
  with the current game state. Nothing is drawn from a callback; the loop checks `rospy.is_shutdown()`
  and closes pygame cleanly.
- **Percentage of `/user_score`.** Defined as best score of the user ÷ all-time high score (see
  section 7), so the answer means "how close is this player to the record".
- **Latched `/user_information`.** The player data is sent once; latching lets `game_node` or
  `result_game_node` start after `info_user_node` and still receive it.
- **Volatile QoS on the ROS2 side.** The Foxy `dynamic_bridge` publishes every bridged topic (except
  `/tf_static`) with *volatile* durability. A `transient_local` subscription would be QoS-incompatible
  and get nothing, so `info_ros2_node` uses the default (volatile) QoS; `info_user_node` advertises the
  topic before asking for the data, so the bridge is ready when the message is published.
- **Mapping rules for the EXTRA.** Because the ROS1 package is `robotinfo_msgs` and the ROS2 one
  `robot_info_msgs`, the bridge cannot pair them by name; `robot_info_msgs/mapping_rules.yaml` (a
  package-level rule, exported in `package.xml` and installed in `share/`) tells it they are the same.

---

## 11. Credits

Group 3 — Godfred Owoahene Ampim, Alberto Iglesias Gallego, Alejandro Carrera Pérez.
Based on our own *Mars Rover* game (first assignment, branch `Game`).
AI tools (Claude) were used as a programming assistant, as allowed in the course; all the code was
reviewed and tested by the group.

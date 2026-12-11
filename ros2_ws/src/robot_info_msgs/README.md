# robot_info_msgs (ROS2 Foxy) — EXTRA: custom message and services through ros1_bridge

ROS2 twin of the ROS1 package `robotinfo_msgs`, with the same definitions:

| File | Definition |
|---|---|
| `msg/GameUserMsg.msg` | `string name` · `string username` · `int64 age` |
| `srv/GetUserScore.srv` | `string username` → `int64 score` |
| `srv/SetGameDifficulty.srv` | `string change_difficulty` → `bool success` |

The ROS1 package is called `robotinfo_msgs` (name given in Part II of the assignment) and the ROS2 one
`robot_info_msgs`, so `ros1_bridge` cannot pair them by name. `mapping_rules.yaml` contains a
package-level rule that pairs every message and service with the same name and fields:

```yaml
-
  ros1_package_name: 'robotinfo_msgs'
  ros2_package_name: 'robot_info_msgs'
```

It is exported in `package.xml` (`<ros1_bridge mapping_rules="mapping_rules.yaml"/>` inside `<export>`)
and installed in `share/robot_info_msgs/` by `CMakeLists.txt`, which is where the bridge looks for it.

## Why the bridge must be built from source

The binary `ros-foxy-ros1-bridge` only knows the message types that existed when it was compiled. The
bridge code for each message/service pair is *generated at build time*, so to bridge our own types it
must be compiled in an environment where both `robotinfo_msgs` (ROS1) and `robot_info_msgs` (ROS2) are
sourced. This is done in a separate workspace, `~/bridge_ws`, outside the repository.

## 1. Build the two message packages

```bash
# Terminal with ONLY Noetic
source /opt/ros/noetic/setup.bash
cd ~/RP_OWOAHENE_IGLESIAS_CARRERA_26/ros1_ws && catkin_make

# Terminal with ONLY Foxy (new terminal, ROS1 not sourced)
source /opt/ros/foxy/setup.bash
cd ~/RP_OWOAHENE_IGLESIAS_CARRERA_26/ros2_ws && colcon build --symlink-install
```

## 2. Build ros1_bridge from source (~/bridge_ws)

Dependencies (already present with `ros-noetic-desktop-full`, `ros-foxy-ros-base`,
`ros-foxy-ros1-bridge` and `python3-colcon-common-extensions`): `git`, `cmake`, `g++`, `libboost-dev`.

```bash
mkdir -p ~/bridge_ws/src && cd ~/bridge_ws/src
git clone -b foxy https://github.com/ros2/ros1_bridge.git

# NEW terminal, in this exact order: ROS1 first, then ROS2
source /opt/ros/noetic/setup.bash
source ~/RP_OWOAHENE_IGLESIAS_CARRERA_26/ros1_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash
source ~/RP_OWOAHENE_IGLESIAS_CARRERA_26/ros2_ws/install/local_setup.bash
cd ~/bridge_ws
export MAKEFLAGS=-j1          # one compiler process: the bridge is huge and WSL runs out of memory
colcon build --symlink-install --packages-select ros1_bridge --cmake-force-configure \
  --parallel-workers 1 --event-handlers console_direct+
```

The configure step prints the generated factories; `robot_info_msgs__msg__GameUserMsg__factories.cpp`,
`robot_info_msgs__srv__GetUserScore__factories.cpp` and `robot_info_msgs__srv__SetGameDifficulty__factories.cpp`
must appear in `~/bridge_ws/build/ros1_bridge/generated/`. With `-j1` the build takes about 27 minutes
(measured on our WSL machine) and uses less than 2 GB of RAM. With more RAM, `MAKEFLAGS=-j4` is faster.
If the compiler is killed (`c++: fatal error: Killed signal terminated program cc1plus`), go back to `-j1`.

## 3. Check the pairs

```bash
# terminal with Noetic + ros1_ws + Foxy + ros2_ws + bridge_ws (same order as above), e.g.:
source /opt/ros/noetic/setup.bash && source ~/RP_OWOAHENE_IGLESIAS_CARRERA_26/ros1_ws/devel/setup.bash
source /opt/ros/foxy/setup.bash && source ~/RP_OWOAHENE_IGLESIAS_CARRERA_26/ros2_ws/install/local_setup.bash
source ~/bridge_ws/install/local_setup.bash
ros2 run ros1_bridge dynamic_bridge --print-pairs | grep robot
```

Expected output:

```
  - 'robot_info_msgs/msg/GameUserMsg' (ROS 2) <=> 'robotinfo_msgs/GameUserMsg' (ROS 1)
  - 'robot_info_msgs/srv/GetUserScore' (ROS 2) <=> 'robotinfo_msgs/GetUserScore' (ROS 1)
  - 'robot_info_msgs/srv/SetGameDifficulty' (ROS 2) <=> 'robotinfo_msgs/SetGameDifficulty' (ROS 1)
```

## 4. Run the demonstration

| Terminal | Environment | Command |
|---|---|---|
| T1 | Noetic | `roscore` |
| T2 | Noetic + `ros1_ws/devel` | `rosrun robot_info game_node.py` |
| T3 | Noetic + `ros1_ws/devel` | `rosrun robot_info result_game_node.py` |
| T4 | Noetic + `ros1_ws/devel` | `rosrun robot_info control_node.py` |
| T5 | Noetic + `ros1_ws` → Foxy + `ros2_ws` → `bridge_ws` | `ros2 run ros1_bridge dynamic_bridge --bridge-all-topics` |
| T6 | Foxy + `ros2_ws/install` | `ros2 run robot_info2 robot_info2_node` |
| T7 | Foxy + `ros2_ws/install` | `ros2 topic echo /user_information` |
| T8 | Noetic + `ros1_ws/devel` | `rosrun robot_info info_user_node.py` (type the player data) |

- T6 logs `Player information from ROS1: name='…', username='…', age=…` and T7 shows the message,
  both with the ROS2 type `robot_info_msgs/msg/GameUserMsg`.
- The ROS1 services are offered in ROS2 by the bridge (`ros2 service list` shows `/difficulty` and
  `/user_score`) and answered by `game_node`:

```bash
# Foxy + ros2_ws/install
ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'hard'}"   # phase1 -> success=True
ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: 'alex'}"   # after a game -> % of the record, else -1
```

**QoS note.** The Foxy `dynamic_bridge` publishes every bridged topic (except `/tf_static`) with
*volatile* durability, so the ROS2 subscribers of `/user_information` use the default (volatile) QoS: a
`transient_local` subscription would be incompatible and receive nothing. `info_user_node` advertises the
topic before asking the player's data, so the bridge is already in place when the message is published.

## Automatic test

`test/extra_selftest.sh` checks the pairs printed by the source-built bridge, then starts (each in a clean
environment) roscore, `game_node`, `result_game_node`, `dynamic_bridge` and `info_ros2_node`, publishes a
player from ROS1 and checks that it arrives in ROS2, calls `/difficulty` and `/user_score` from ROS2, plays
one game automatically and checks `/user_score` again (100 %) and that `/difficulty` is refused in phase3.

```bash
bash ros2_ws/src/robot_info_msgs/test/extra_selftest.sh           # full test (~2-3 min)
bash ros2_ws/src/robot_info_msgs/test/extra_selftest.sh --quick   # without playing a game
```

# robot_info2 (ROS2 Foxy)

ROS2 listener of the Mars Rover game. The ROS1 `control_node` publishes the player's commands on
`/keyboard_control` (`std_msgs/String`); `ros1_bridge` forwards them to ROS2, where the node
`info_ros2_node` (executable `robot_info2_node`):

- logs every command it receives (`[#n] Direction received: UP`, `[#n] Command received: START`…);
- every `summary_period` seconds (parameter, default 5.0) logs how many `UP`/`DOWN`/`LEFT`/`RIGHT`
  and other commands arrived so far (only when something new arrived);
- if the optional package `robot_info_msgs` (EXTRA part) is built, also logs the player data on
  `/user_information`. Without it the node works the same. This needs the `ros1_bridge` built from
  source (see `../robot_info_msgs/README.md`). The subscription uses the default (volatile) QoS because
  the Foxy `dynamic_bridge` publishes bridged topics as volatile; a `transient_local` one would not match.

| Kind | Name | Type |
|---|---|---|
| subscription | `/keyboard_control` | `std_msgs/msg/String` |
| subscription (EXTRA, optional) | `/user_information` | `robot_info_msgs/msg/GameUserMsg` |
| parameter | `summary_period` | double, seconds (default 5.0) |

## Build

```bash
# in a terminal WITHOUT ROS1 sourced
source /opt/ros/foxy/setup.bash
cd ros2_ws && colcon build --symlink-install
source install/setup.bash
```

## Run (with the ROS1 game and the bridge)

```bash
# T1: roscore                                   (Noetic)
# T2: ros2 run ros1_bridge dynamic_bridge --bridge-all-topics   (source Noetic FIRST, then Foxy)
# T3: ros2 run robot_info2 robot_info2_node                     (Foxy + ros2_ws/install)
# T4: rosrun robot_info control_node.py                         (Noetic + ros1_ws/devel)
# optional: ros2 run robot_info2 robot_info2_node --ros-args -p summary_period:=2.0
```

## Record and inspect the rosbag (from ROS2)

```bash
ros2 bag record -o robot_info2.bag /keyboard_control   # Ctrl+C to stop
ros2 bag info robot_info2.bag
```

The recording saved in the repository is `bags/robot_info2.bag` (157 `std_msgs/msg/String` messages of
a short game session: START, the four directions held at 30 Hz, a diagonal, PAUSE, UPGRADE_1).

## Automatic test

`test/bridge_selftest.sh` starts (each in a clean environment) roscore, `game_node`, `dynamic_bridge`,
`info_ros2_node` and `ros2 bag record`; it plays a short game session on `/keyboard_control` from ROS1
and checks that the game reacts, that every command arrives in ROS2 and that the bag holds them.

```bash
bash ros2_ws/src/robot_info2/test/bridge_selftest.sh            # test only
bash ros2_ws/src/robot_info2/test/bridge_selftest.sh --record   # also overwrite bags/robot_info2.bag
```

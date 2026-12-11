#!/usr/bin/env bash
# Opens every terminal of the video demo, in the right order, each one a titled xterm with its own clean
# environment (only Noetic, only Foxy, or Noetic + Foxy + the source-built bridge):
#   1 roscore                                    (ROS1)
#   2 ros1_bridge dynamic_bridge                 (ROS1 + ROS2 + ~/bridge_ws: custom msg/srv, EXTRA)
#   3 info_ros2_node                             (ROS2)
#   4 ros2 bag record /keyboard_control          (ROS2, in ~/video_bags/<date>/)
#   5 ros2 topic echo /user_information          (ROS2, EXTRA)
#   6 ROS1 commands  (free terminal: rosservice / rosparam / rostopic)
#   7 ROS2 commands  (free terminal: ros2 service call / ros2 bag info)
#   8 roslaunch robot_info robot_info.launch     (ROS1; opens the game, the control pad and the
#                                                 info_user_node xterm, which is the last window)
# Each window prints its command before running it. When the command ends (Ctrl+C) the window stays
# open with the same environment (arrow up repeats the command).
# Usage:  bash scripts/video_demo.sh            (stop everything: Ctrl+C in each window, or
#         bash scripts/video_demo.sh --stop      closes all the demo windows)
set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BRIDGE_WS="${BRIDGE_WS:-$HOME/bridge_ws}"
BAG_DIR="$HOME/video_bags/$(date +%Y%m%d_%H%M%S)"
RC_DIR="$(mktemp -d /tmp/video_demo.XXXX)"
TITLE_PREFIX="DEMO"
FONT_SIZE="${FONT_SIZE:-10}"

ROS1_ENV="source /opt/ros/noetic/setup.bash && source '$REPO/ros1_ws/devel/setup.bash'"
ROS2_ENV="source /opt/ros/foxy/setup.bash && source '$REPO/ros2_ws/install/setup.bash'"
if [ -f "$BRIDGE_WS/install/local_setup.bash" ]; then
  BRIDGE_ENV="$ROS1_ENV && $ROS2_ENV && source '$BRIDGE_WS/install/local_setup.bash'"
  BRIDGE_KIND="source-built bridge (custom msg/srv)"
else
  BRIDGE_ENV="source /opt/ros/noetic/setup.bash && source /opt/ros/foxy/setup.bash"
  BRIDGE_KIND="BINARY bridge: $BRIDGE_WS not built, /user_information and the services will NOT cross"
fi

if [ "${1:-}" = "--stop" ]; then
  pkill -f "xterm -T $TITLE_PREFIX" && echo "Demo windows closed."; exit 0
fi

# --- Checks -------------------------------------------------------------------------------------
command -v xterm >/dev/null || { echo "xterm is missing: sudo apt install xterm"; exit 1; }
[ -f "$REPO/ros1_ws/devel/setup.bash" ] || { echo "Build ros1_ws first (catkin_make)."; exit 1; }
[ -f "$REPO/ros2_ws/install/setup.bash" ] || { echo "Build ros2_ws first (colcon build)."; exit 1; }
in_ros1() { env -i HOME="$HOME" PATH=/usr/bin:/bin bash --norc -c "$ROS1_ENV && $*"; }
if in_ros1 "rostopic list" >/dev/null 2>&1; then
  echo "A roscore is already running: close it first so the demo starts clean."; exit 1
fi
echo "Bridge: $BRIDGE_KIND"

# --- One window ---------------------------------------------------------------------------------
# open_terminal <title> <environment> <geometry> <command (empty = free terminal)> [hint lines]
open_terminal() {
  local title="$1" environment="$2" geometry="$3" command="$4" hint="${5:-}"
  local rc="$RC_DIR/$(echo "$title" | tr -c 'A-Za-z0-9' '_').rc"
  cat >"$rc" <<EOF
$environment
cd '$REPO'
PS1='\[\e[1;33m\]$title\[\e[0m\] \w\$ '
echo -e '\e[1;35m=== $title ===\e[0m'
EOF
  if [ -n "$hint" ]; then
    printf 'echo -e %q\n' "\e[0;36m$hint\e[0m" >>"$rc"
  fi
  if [ -n "$command" ]; then
    printf 'history -s %q\necho -e %q\nsleep 1.5\neval %q\n' "$command" "\e[1;32m\$ $command\e[0m" "$command" >>"$rc"
  fi
  xterm -T "$TITLE_PREFIX $title" -geometry "$geometry" -fa Monospace -fs "$FONT_SIZE" -sl 5000 \
    -e env -i HOME="$HOME" PATH=/usr/local/bin:/usr/bin:/bin TERM=xterm-256color LANG="${LANG:-C.UTF-8}" \
      DISPLAY="${DISPLAY:-:0}" WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}" XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-}" \
      PULSE_SERVER="${PULSE_SERVER:-}" ${ROS_DOMAIN_ID:+ROS_DOMAIN_ID=$ROS_DOMAIN_ID} \
      bash --rcfile "$rc" -i &
}

wait_for_master() {
  for _ in $(seq 40); do in_ros1 "rostopic list" >/dev/null 2>&1 && return 0; sleep 0.5; done
  echo "roscore did not start."; exit 1
}

# --- The demo, in order -------------------------------------------------------------------------
mkdir -p "$BAG_DIR"
echo "1/8 roscore"
open_terminal "1 roscore [ROS1]" "$ROS1_ENV" 90x12+0+0 "roscore"
wait_for_master

echo "2/8 ros1_bridge"
open_terminal "2 ros1_bridge [ROS1+ROS2]" "$BRIDGE_ENV" 90x12+0+250 \
  "ros2 run ros1_bridge dynamic_bridge --bridge-all-topics" "$BRIDGE_KIND"
sleep 4

echo "3/8 info_ros2_node"
open_terminal "3 info_ros2_node [ROS2]" "$ROS2_ENV" 90x14+0+500 "ros2 run robot_info2 robot_info2_node"
sleep 3

echo "4/8 ros2 bag record (in $BAG_DIR)"
open_terminal "4 ros2 bag record [ROS2]" "$ROS2_ENV && cd '$BAG_DIR'" 90x8+0+780 \
  "cd '$BAG_DIR' && ros2 bag record -o robot_info2.bag /keyboard_control" \
  "Ctrl+C here at the end, then: ros2 bag info robot_info2.bag"
sleep 2

echo "5/8 ros2 topic echo /user_information"
open_terminal "5 ros2 topic echo [ROS2]" "$ROS2_ENV" 70x12+760+0 "ros2 topic echo /user_information"
sleep 1

echo "6/8 and 7/8 free command terminals"
open_terminal "6 ROS1 commands" "$ROS1_ENV" 100x12+760+620 "" \
  "Commands for the video:\n  rosparam list | grep game_node\n  rosparam get /game_node/screen_param\n  rosparam get /game_node/user_name\n  rosparam set /game_node/change_player_color 3\n  rosservice call /difficulty \"change_difficulty: 'easy'\"\n  rosservice call /user_score \"username: 'USER'\""
open_terminal "7 ROS2 commands" "$ROS2_ENV" 100x10+760+860 "" \
  "Commands for the video:\n  ros2 node list\n  ros2 service call /user_score robot_info_msgs/srv/GetUserScore \"{username: 'USER'}\"\n  ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty \"{change_difficulty: 'hard'}\"\n  ros2 bag info $BAG_DIR/robot_info2.bag"
sleep 2

echo "8/8 roslaunch (game, control pad, result_game_node and the info_user_node xterm)"
open_terminal "8 roslaunch robot_info [ROS1]" "$ROS1_ENV" 100x14+760+300 "roslaunch robot_info robot_info.launch"

echo
echo "All demo windows are open. Type the player data in the 'Mars Rover - player information' xterm."
echo "Bag folder: $BAG_DIR    |    close all windows: bash scripts/video_demo.sh --stop"

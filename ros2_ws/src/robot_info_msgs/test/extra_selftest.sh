#!/usr/bin/env bash
# Headless self-test of the EXTRA part: custom message and services bridged between ROS1 and ROS2
# with the ros1_bridge built from source (no human needed, no windows: SDL dummy video driver).
# Usage (from the repo root, after catkin_make in ros1_ws, colcon build in ros2_ws and building
# ros1_bridge from source in ~/bridge_ws, see ros2_ws/src/robot_info_msgs/README.md):
#   bash ros2_ws/src/robot_info_msgs/test/extra_selftest.sh           # full test (plays one game, ~2-3 min)
#   bash ros2_ws/src/robot_info_msgs/test/extra_selftest.sh --quick   # skip the game (/user_score = -1 only)
#   BRIDGE_WS=/path/to/bridge_ws bash ...                              # bridge workspace elsewhere
# Every process runs in its own clean environment (only Noetic, only Foxy, or Noetic + Foxy + the
# source-built bridge), so it also works when ~/.bashrc sources ROS1. It starts its own roscore if none
# is running. Flow: info_user-like ROS1 publisher -> /user_information (robotinfo_msgs/GameUserMsg) ->
# dynamic_bridge -> info_ros2_node (robot_info_msgs/msg/GameUserMsg); ros2 service call /difficulty and
# /user_score (robot_info_msgs/srv/...) -> dynamic_bridge -> game_node (robotinfo_msgs/srv/...).
set -u
set -m  # job control: each background process gets its own process group (clean shutdown)
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
BRIDGE_WS="${BRIDGE_WS:-$HOME/bridge_ws}"
ROS1_SETUP="source /opt/ros/noetic/setup.bash && source '$REPO/ros1_ws/devel/setup.bash'"
ROS2_SETUP="source /opt/ros/foxy/setup.bash && source '$REPO/ros2_ws/install/setup.bash'"
# Order matters: ROS1 first, then ROS2, then the bridge built from source (it overlays the binary one)
BRIDGE_SETUP="$ROS1_SETUP && $ROS2_SETUP && source '$BRIDGE_WS/install/local_setup.bash'"
QUICK=0; [ "${1:-}" = "--quick" ] && QUICK=1
TMP="$(mktemp -d)"; LOG="$TMP/logs"; mkdir -p "$LOG"
PLAYER_NAME="Extra Tester"; PLAYER_USERNAME="extra"; PLAYER_AGE=21
GAME_TIMEOUT=180  # seconds to wait for the rover to lose all its lives
PASS=0; FAIL=0; PIDS=()

clean_env() {  # clean_env "<setup commands>" "<command>": run in a fresh environment (no ~/.bashrc)
  env -i HOME="$HOME" PATH=/usr/local/bin:/usr/bin:/bin TERM="${TERM:-xterm}" ROS_HOME="$TMP" \
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYTHONUNBUFFERED=1 RCUTILS_LOGGING_BUFFERED_STREAM=0 \
    ${ROS_DOMAIN_ID:+ROS_DOMAIN_ID=$ROS_DOMAIN_ID} bash --norc -c "$1 && $2"
}
in_ros1() { clean_env "$ROS1_SETUP" "$*"; }
in_ros2() { clean_env "$ROS2_SETUP" "$*"; }
in_bridge() { clean_env "$BRIDGE_SETUP" "$*"; }
start() {  # start <log name> <setup> <command>: background process (exec: the PID is the real process)
  clean_env "$2" "exec $3" >"$LOG/$1.log" 2>&1 & PIDS+=($!)
}
check() {  # check "description" command...
  if "${@:2}" >/dev/null 2>&1; then echo "  [PASS] $1"; PASS=$((PASS + 1)); else echo "  [FAIL] $1"; FAIL=$((FAIL + 1)); fi
}
log_has() { grep -q "$2" "$LOG/$1.log"; }
ros2_call() {  # ros2_call <log name> <service> <type> <request>: call a ROS1 service from ROS2
  in_ros2 "timeout 20 ros2 service call $2 $3 \"$4\"" >"$LOG/$1.log" 2>&1
  sed -n '/^response:/,$p' "$LOG/$1.log"
}
wait_for() {  # wait_for <seconds> command...: retry a command every 0.5 s until it succeeds
  local tries=$(($1 * 2)); shift
  for _ in $(seq "$tries"); do "$@" >/dev/null 2>&1 && return 0; sleep 0.5; done; return 1
}
stop_group() { kill "-$1" -- "-$2" 2>/dev/null; }
cleanup() { for pid in "${PIDS[@]}"; do stop_group INT "$pid"; done; sleep 3
            for pid in "${PIDS[@]}"; do stop_group KILL "$pid"; done; wait 2>/dev/null; }
trap cleanup EXIT

echo "== Workspaces and message pairs"
check "ros1_ws is built (robotinfo_msgs/GameUserMsg)" in_ros1 "rosmsg show robotinfo_msgs/GameUserMsg"
check "ros2_ws is built (robot_info_msgs/msg/GameUserMsg)" in_ros2 "ros2 interface show robot_info_msgs/msg/GameUserMsg"
check "mapping_rules.yaml installed in the share directory" \
  in_ros2 "test -f \$(ros2 pkg prefix robot_info_msgs)/share/robot_info_msgs/mapping_rules.yaml"
check "ros1_bridge built from source in $BRIDGE_WS" test -f "$BRIDGE_WS/install/ros1_bridge/lib/ros1_bridge/dynamic_bridge"
check "the source-built bridge is the one used" in_bridge "ros2 pkg prefix ros1_bridge | grep -q '$BRIDGE_WS'"
in_bridge "ros2 run ros1_bridge dynamic_bridge --print-pairs" >"$LOG/pairs.log" 2>&1
grep -i robot "$LOG/pairs.log"
for pair in "msg/GameUserMsg.*robotinfo_msgs/GameUserMsg" "srv/GetUserScore.*robotinfo_msgs/GetUserScore" \
            "srv/SetGameDifficulty.*robotinfo_msgs/SetGameDifficulty"; do
  check "--print-pairs: robot_info_msgs/$pair" grep -q "robot_info_msgs/$pair" "$LOG/pairs.log"
done

echo "== ROS1 side: roscore, game_node, result_game_node"
if ! in_ros1 "rostopic list" >/dev/null 2>&1; then
  start roscore "$ROS1_SETUP" "roscore"
  wait_for 15 in_ros1 "rostopic list"
fi
check "roscore is running" in_ros1 "rostopic list"
start game_node "$ROS1_SETUP" "rosrun robot_info game_node.py"
start result_game_node "$ROS1_SETUP" "rosrun robot_info result_game_node.py"
check "game_node offers /user_score and /difficulty" wait_for 20 in_ros1 "rosservice list | grep -q /user_score && rosservice list | grep -q /difficulty"

echo "== Bridge (built from source) and ROS2 side: dynamic_bridge, info_ros2_node"
start bridge "$BRIDGE_SETUP" "ros2 run ros1_bridge dynamic_bridge --bridge-all-topics"
start info_ros2_node "$ROS2_SETUP" "ros2 run robot_info2 robot_info2_node"
check "info_ros2_node uses robot_info_msgs" wait_for 15 log_has info_ros2_node "robot_info_msgs found"
check "ROS1 services visible in ROS2" \
  wait_for 20 in_ros2 "ros2 service list | grep -q /user_score && ros2 service list | grep -q /difficulty"

echo "== Player information: ROS1 publisher (like info_user_node) -> ROS2"
cat >"$TMP/publish_player.py" <<EOF
"""Advertise /user_information first (as info_user_node does), then publish the player once (latched)."""
import rospy
from robotinfo_msgs.msg import GameUserMsg

rospy.init_node("extra_selftest_player")
pub = rospy.Publisher("/user_information", GameUserMsg, queue_size=1, latch=True)
while pub.get_num_connections() < 3 and not rospy.is_shutdown():  # game_node, result_game_node, bridge
    rospy.sleep(0.2)
rospy.sleep(3.0)  # let the bridge's ROS2 publisher match info_ros2_node (like a human typing the data)
pub.publish(GameUserMsg(name="$PLAYER_NAME", username="$PLAYER_USERNAME", age=$PLAYER_AGE))
rospy.loginfo("Player published.")
rospy.spin()
EOF
start player "$ROS1_SETUP" "python3 '$TMP/publish_player.py'"
check "game_node received the player" wait_for 40 log_has game_node "Player received"
check "bridge created robotinfo_msgs/GameUserMsg -> robot_info_msgs/msg/GameUserMsg" \
  wait_for 10 log_has bridge "robotinfo_msgs/GameUserMsg to ROS 2 robot_info_msgs/msg/GameUserMsg"
check "info_ros2_node logged the player from ROS1" \
  wait_for 10 log_has info_ros2_node "Player information from ROS1: name='$PLAYER_NAME', username='$PLAYER_USERNAME', age=$PLAYER_AGE"
grep "Player information" "$LOG/info_ros2_node.log"

echo "== Services called from ROS2, answered by game_node in ROS1"
ros2_call srv_difficulty_phase1 /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'hard'}"
check "ros2 service call /difficulty hard (phase1) -> success=True" log_has srv_difficulty_phase1 "success=True"
check "game_node changed the difficulty to hard" log_has game_node "Difficulty set to hard."
ros2_call srv_score_unknown /user_score robot_info_msgs/srv/GetUserScore "{username: 'nobody'}"
check "ros2 service call /user_score nobody -> score=-1" log_has srv_score_unknown "score=-1"

if [ "$QUICK" -eq 0 ]; then
  echo "== Playing one game until the rover loses its lives (up to $GAME_TIMEOUT s; upgrades picked automatically)"
  in_ros1 "rostopic pub -1 /keyboard_control std_msgs/String \"data: 'START'\"" >/dev/null 2>&1
  start upgrades "$ROS1_SETUP" "rostopic pub -r 2 /keyboard_control std_msgs/String \"data: 'UPGRADE_1'\""
  in_ros1 "timeout $GAME_TIMEOUT rostopic echo -n 1 /result_information" >"$LOG/result.txt" 2>&1
  stop_group INT "${PIDS[-1]}"
  check "final score published on /result_information" grep -q "data:" "$LOG/result.txt"
  sleep 2
  ros2_call srv_score_player /user_score robot_info_msgs/srv/GetUserScore "{username: '$PLAYER_USERNAME'}"
  check "ros2 service call /user_score $PLAYER_USERNAME -> score=100 (first game is the record)" \
    log_has srv_score_player "score=100"
  ros2_call srv_difficulty_phase3 /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'easy'}"
  check "ros2 service call /difficulty easy (phase3) -> success=False" log_has srv_difficulty_phase3 "success=False"
fi

echo
echo "Logs in $LOG"
echo "RESULT: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

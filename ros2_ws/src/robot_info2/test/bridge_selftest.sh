#!/usr/bin/env bash
# Headless self-test of the ROS1 -> ROS2 bridge (no human needed, no windows: SDL dummy video driver).
# Usage (from the repo root, after catkin_make in ros1_ws and colcon build in ros2_ws):
#   bash ros2_ws/src/robot_info2/test/bridge_selftest.sh            # test only (bag in a temp folder)
#   bash ros2_ws/src/robot_info2/test/bridge_selftest.sh --record   # also save bags/robot_info2.bag
# Every process runs in its own clean environment (only Noetic, only Foxy, or Noetic + Foxy for the
# bridge), so it also works when ~/.bashrc sources ROS1. It starts its own roscore if none is running.
# Flow: game_node + a player on /user_information (ROS1) -> dynamic_bridge -> info_ros2_node and
# ros2 bag record (ROS2); a ROS1 publisher plays a short game session on /keyboard_control.
set -u
set -m  # job control: background processes receive SIGINT (so ros2 bag record closes the bag cleanly)
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
ROS1_SETUP="source /opt/ros/noetic/setup.bash && source '$REPO/ros1_ws/devel/setup.bash'"
ROS2_SETUP="source /opt/ros/foxy/setup.bash && source '$REPO/ros2_ws/install/setup.bash'"
BRIDGE_SETUP="source /opt/ros/noetic/setup.bash && source /opt/ros/foxy/setup.bash"
RECORD=0; [ "${1:-}" = "--record" ] && RECORD=1
TMP="$(mktemp -d)"; LOG="$TMP/logs"; mkdir -p "$LOG"
BAG="$TMP/robot_info2.bag"
PASS=0; FAIL=0; PIDS=()

clean_env() {  # clean_env "<setup commands>" "<command>": run in a fresh environment (no ~/.bashrc)
  env -i HOME="$HOME" PATH=/usr/local/bin:/usr/bin:/bin TERM="${TERM:-xterm}" ROS_HOME="$TMP" \
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYTHONUNBUFFERED=1 RCUTILS_LOGGING_BUFFERED_STREAM=0 \
    ${ROS_DOMAIN_ID:+ROS_DOMAIN_ID=$ROS_DOMAIN_ID} bash --norc -c "$1 && $2"
}
in_ros1() { clean_env "$ROS1_SETUP" "$*"; }
in_ros2() { clean_env "$ROS2_SETUP" "$*"; }
start() {  # start <log name> <setup> <command>: background process (exec: the PID is the real process)
  clean_env "$2" "exec $3" >"$LOG/$1.log" 2>&1 & PIDS+=($!)
}
check() {  # check "description" command...
  if "${@:2}" >/dev/null 2>&1; then echo "  [PASS] $1"; PASS=$((PASS + 1)); else echo "  [FAIL] $1"; FAIL=$((FAIL + 1)); fi
}
log_has() { grep -q "$2" "$LOG/$1.log"; }
stop_group() {  # stop_group <signal> <pid>: signal the whole process group (ros2 run / roscore children too)
  kill "-$1" -- "-$2" 2>/dev/null
}
cleanup() { for pid in "${PIDS[@]}"; do stop_group INT "$pid"; done; sleep 3
            for pid in "${PIDS[@]}"; do stop_group KILL "$pid"; done; wait 2>/dev/null; }
trap cleanup EXIT

echo "== Workspaces"
check "ros1_ws is built (robot_info found)" in_ros1 "rospack find robot_info"
check "ros2_ws is built (robot_info2_node found)" in_ros2 "ros2 pkg executables robot_info2 | grep -q robot_info2_node"
check "ros1_bridge is installed" clean_env "$BRIDGE_SETUP" "ros2 pkg prefix ros1_bridge"

echo "== ROS1 side: roscore, game_node and a player"
if ! in_ros1 "rostopic list" >/dev/null 2>&1; then
  start roscore "$ROS1_SETUP" "roscore"
  for _ in $(seq 30); do in_ros1 "rostopic list" >/dev/null 2>&1 && break; sleep 0.5; done
fi
check "roscore is running" in_ros1 "rostopic list"
start game_node "$ROS1_SETUP" "rosrun robot_info game_node.py"
in_ros1 "rostopic pub -1 /user_information robotinfo_msgs/GameUserMsg \"{name: 'Bridge Tester', username: 'bridge', age: 21}\"" >/dev/null 2>&1
sleep 2
check "game_node received the player" log_has game_node "Player received"

echo "== Bridge and ROS2 side: dynamic_bridge, info_ros2_node, ros2 bag record"
start bridge "$BRIDGE_SETUP" "ros2 run ros1_bridge dynamic_bridge --bridge-all-topics"
start info_ros2_node "$ROS2_SETUP" "ros2 run robot_info2 robot_info2_node --ros-args -p summary_period:=2.0"
start rosbag "$ROS2_SETUP" "ros2 bag record -o '$BAG' /keyboard_control"
sleep 4
check "info_ros2_node is running" in_ros2 "ros2 node list | grep -qx /info_ros2_node"

echo "== Playing a short game session on /keyboard_control from ROS1 (~6 s)"
cat >"$TMP/play_session.py" <<'EOF'
"""Publish a realistic sequence of control_node commands (30 Hz while a direction is held)."""
import rospy
from std_msgs.msg import String

RATE_HZ = 30
SESSION = [("START", 0), ("RIGHT", 1.0), ("UP", 0.8), ("LEFT", 1.0), ("DOWN", 0.6),
           ("UP+RIGHT", 0.6), ("PAUSE", 0), ("PAUSE", 0), ("UPGRADE_1", 0), ("LEFT", 0.5)]

rospy.init_node("bridge_selftest_player")
pub = rospy.Publisher("/keyboard_control", String, queue_size=50)
while pub.get_num_connections() < 2 and not rospy.is_shutdown():  # game_node + the bridge
    rospy.sleep(0.2)
rospy.sleep(3.0)  # let the bridge create its ROS2 publisher and the ROS2 subscribers match it
rate = rospy.Rate(RATE_HZ)
for command, seconds in SESSION:
    if seconds == 0:
        pub.publish(command)
        rospy.loginfo("one-shot %s", command)
        rospy.sleep(0.3)
        continue
    for _ in range(int(seconds * RATE_HZ)):
        for direction in command.split("+"):  # diagonal = both directions in the same cycle
            pub.publish(direction)
        rate.sleep()
    rospy.loginfo("held %s for %.1f s", command, seconds)
rospy.sleep(1.0)
EOF
check "ROS1 publisher connected to the bridge and played the session" \
  in_ros1 "timeout 40 python3 '$TMP/play_session.py'"
sleep 3

echo "== Results"
check "bridge passed std_msgs/String from ROS1 to ROS2" log_has bridge "ROS 1 std_msgs/String to ROS 2 std_msgs/msg/String"
check "game_node entered the game phase (START through ROS1)" log_has game_node "Game phase started."
check "info_ros2_node logged START" log_has info_ros2_node "Command received: START"
for direction in UP DOWN LEFT RIGHT; do
  check "info_ros2_node logged direction $direction" log_has info_ros2_node "Direction received: $direction"
done
check "info_ros2_node logged PAUSE and UPGRADE_1" \
  bash -c "grep -q 'Command received: PAUSE' '$LOG/info_ros2_node.log' && grep -q 'Command received: UPGRADE_1' '$LOG/info_ros2_node.log'"
check "info_ros2_node printed a per-direction summary" log_has info_ros2_node "Summary: .* UP=[1-9]"
RECEIVED=$(grep -c "received:" "$LOG/info_ros2_node.log")
echo "  ($RECEIVED commands received in ROS2)"
check "more than 100 commands arrived in ROS2" test "$RECEIVED" -gt 100

stop_group INT "${PIDS[-1]}"; sleep 3  # stop ros2 bag record cleanly (writes metadata.yaml)
in_ros2 "ros2 bag info '$BAG'" >"$LOG/bag_info.txt" 2>&1
check "bag folder has metadata.yaml and a .db3 file" bash -c "ls '$BAG'/metadata.yaml '$BAG'/*.db3"
check "ros2 bag info shows /keyboard_control (std_msgs/msg/String)" \
  grep -q "Topic: /keyboard_control | Type: std_msgs/msg/String" "$LOG/bag_info.txt"
BAG_COUNT=$(grep -o "Messages: *[0-9]*" "$LOG/bag_info.txt" | head -1 | grep -o "[0-9]*$")
echo "  (${BAG_COUNT:-0} messages in the bag)"
check "the bag contains more than 100 messages" test "${BAG_COUNT:-0}" -gt 100
cat "$LOG/bag_info.txt"

if [ "$RECORD" -eq 1 ] && [ "$FAIL" -eq 0 ]; then
  rm -rf "$REPO/bags/robot_info2.bag" && cp -r "$BAG" "$REPO/bags/robot_info2.bag"
  echo "Bag saved in $REPO/bags/robot_info2.bag"
fi
echo
echo "Logs in $LOG"
echo "RESULT: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

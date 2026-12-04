#!/usr/bin/env bash
# Headless self-test of the ROS1 part (no human needed, no windows: SDL dummy video driver).
# Usage (from ros1_ws, after catkin_make):  bash src/robot_info/test/selftest.sh
# It starts its own roscore if none is running, plays one game by itself and checks the topics.
set -u
WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
source /opt/ros/noetic/setup.bash
source "$WS/devel/setup.bash"
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYTHONUNBUFFERED=1
export ROS_HOME="$(mktemp -d)"  # private log folder and high score file for the test
LOG="$ROS_HOME/selftest"; mkdir -p "$LOG"
PASS=0; FAIL=0; PIDS=()

check() {  # check "description" command...
  if "${@:2}" >/dev/null 2>&1; then echo "  [PASS] $1"; PASS=$((PASS + 1)); else echo "  [FAIL] $1"; FAIL=$((FAIL + 1)); fi
}
cleanup() { for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null; done; wait 2>/dev/null; }
trap cleanup EXIT

if ! rostopic list >/dev/null 2>&1; then
  roscore >"$LOG/roscore.log" 2>&1 & PIDS+=($!)
  for _ in $(seq 30); do rostopic list >/dev/null 2>&1 && break; sleep 0.5; done
fi

echo "== Unit tests of the game logic"
check "game_logic unit tests" python3 "$WS/src/robot_info/test/test_game_logic.py"

echo "== Starting game_node and result_game_node"
rosrun robot_info game_node.py >"$LOG/game_node.log" 2>&1 & PIDS+=($!)
rosrun robot_info result_game_node.py >"$LOG/result_game_node.log" 2>&1 & PIDS+=($!)
sleep 4
check "game_node is running" bash -c "rosnode list | grep -qx /game_node"
check "result_game_node is running" bash -c "rosnode list | grep -qx /result_game_node"
check "welcome phase logged" grep -q "Welcome phase started." "$LOG/game_node.log"

echo "== info_user_node with invalid answers first (empty name, username with spaces, bad ages)"
printf '\nTest Pilot\nbad user\ntester\nabc\n500\n21\n' | rosrun robot_info info_user_node.py >"$LOG/info_user_node.log" 2>&1 & PIDS+=($!)
sleep 4
check "invalid input re-asked" grep -q "cannot contain spaces" "$LOG/info_user_node.log"
check "/user_information latched message" bash -c "rostopic echo -n 1 /user_information | grep -q 'username: \"tester\"'"
check "game_node received the player" grep -q "Player received: name='Test Pilot'" "$LOG/game_node.log"
check "result_game_node stored the player" grep -q "Player stored" "$LOG/result_game_node.log"

echo "== START and directions on /keyboard_control"
rostopic pub -1 /keyboard_control std_msgs/String "data: 'START'" >/dev/null
sleep 1
check "game phase logged" grep -q "Game phase started." "$LOG/game_node.log"
rostopic pub -r 30 /keyboard_control std_msgs/String "data: 'LEFT'" >/dev/null & PUB=$!
sleep 2; kill $PUB
rostopic pub -1 /keyboard_control std_msgs/String "data: 'PAUSE'" >/dev/null
sleep 0.5
check "PAUSE handled" grep -q "Game paused." "$LOG/game_node.log"
rostopic pub -1 /keyboard_control std_msgs/String "data: 'PAUSE'" >/dev/null
rostopic pub -1 /keyboard_control std_msgs/String "data: 'jump'" >/dev/null
sleep 0.5
check "unknown command warned" grep -q "Unknown command" "$LOG/game_node.log"

echo "== Waiting for the rover to lose its lives (up to 3 minutes; upgrades are picked automatically)"
rostopic pub -r 2 /keyboard_control std_msgs/String "data: 'UPGRADE_1'" >/dev/null 2>&1 & UPGRADES=$!
timeout 180 rostopic echo -n 1 /result_information >"$LOG/result.txt" 2>&1
kill $UPGRADES
check "final phase logged" grep -q "Final phase reached, calculating score." "$LOG/game_node.log"
check "score published on /result_information" grep -q "data:" "$LOG/result.txt"
sleep 1
check "result box printed" grep -q "FINISHED" "$LOG/result_game_node.log"

echo "== RESTART and QUIT"
rostopic pub -1 /keyboard_control std_msgs/String "data: 'RESTART'" >/dev/null
sleep 1
check "back to the welcome phase" bash -c "[ \$(grep -c 'Welcome phase started.' '$LOG/game_node.log') -ge 2 ]"
rostopic pub -1 /keyboard_control std_msgs/String "data: 'QUIT'" >/dev/null
sleep 2
check "game_node closed cleanly" grep -q "game_node closed cleanly." "$LOG/game_node.log"

echo
echo "Logs in $LOG"
echo "RESULT: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

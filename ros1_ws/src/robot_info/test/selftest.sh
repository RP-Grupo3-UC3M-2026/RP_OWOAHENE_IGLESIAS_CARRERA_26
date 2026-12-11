#!/usr/bin/env bash
# Headless self-test of the ROS1 part (no human needed, no windows: SDL dummy video driver).
# Usage (from ros1_ws, after catkin_make):  bash src/robot_info/test/selftest.sh
# It starts its own roscore if none is running, plays one game by itself and checks the topics, the
# /difficulty and /user_score services, the game_node parameters and the launch file.
WS="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
source /opt/ros/noetic/setup.bash  # before set -u: the ROS setup scripts read unset variables
source "$WS/devel/setup.bash"
set -u
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYTHONUNBUFFERED=1
export ROS_HOME="$(mktemp -d)"  # private log folder and high score file for the test
LOG="$ROS_HOME/selftest"; mkdir -p "$LOG"
PASS=0; FAIL=0; PIDS=()

check() {  # check "description" command...
  if "${@:2}" >/dev/null 2>&1; then echo "  [PASS] $1"; PASS=$((PASS + 1)); else echo "  [FAIL] $1"; FAIL=$((FAIL + 1)); fi
}
service_is() {  # service_is <service> <args> <expected text in the answer>
  rosservice call "$1" "$2" 2>&1 | grep -q "$3"
}
param_is() {  # param_is <param> <expected value>
  [ "$(rosparam get "$1" 2>/dev/null)" = "$2" ]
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

echo "== Parameters and services before any player"
check "param /game_node/screen_param = phase1" param_is /game_node/screen_param phase1
check "param /game_node/change_player_color = 2 (default)" param_is /game_node/change_player_color 2
check "param /game_node/user_name exists" rosparam get /game_node/user_name
check "/user_score of an unknown user = -1" service_is /user_score "username: 'nobody'" "score: -1"

echo "== info_user_node with invalid answers first (empty name, username with spaces, bad ages)"
printf '\nTest Pilot\nbad user\ntester\nabc\n500\n21\nextreme\nhard\n' | rosrun robot_info info_user_node.py >"$LOG/info_user_node.log" 2>&1 & PIDS+=($!)
sleep 4
check "invalid input re-asked" grep -q "cannot contain spaces" "$LOG/info_user_node.log"
check "/user_information latched message" bash -c "rostopic echo -n 1 /user_information | grep -q 'username: \"tester\"'"
check "game_node received the player" grep -q "Player received: name='Test Pilot'" "$LOG/game_node.log"
check "result_game_node stored the player" grep -q "Player stored" "$LOG/result_game_node.log"
check "param user_name = tester" param_is /game_node/user_name tester
check "invalid difficulty re-asked" grep -q "Unknown difficulty 'extreme'" "$LOG/info_user_node.log"
check "info_user_node got /difficulty success: True" grep -q "'hard' -> success: True" "$LOG/info_user_node.log"
check "game_node set the difficulty to hard" grep -q "Difficulty set to hard." "$LOG/game_node.log"

echo "== /difficulty in phase1 (case-insensitive; invalid values rejected)"
check "/difficulty 'Easy' in phase1 -> True" service_is /difficulty "change_difficulty: 'Easy'" "success: True"
check "/difficulty 'extreme' -> False" service_is /difficulty "change_difficulty: 'extreme'" "success: False"
check "/difficulty 'HARD' in phase1 -> True" service_is /difficulty "change_difficulty: 'HARD'" "success: True"

echo "== START and directions on /keyboard_control"
rostopic pub -1 /keyboard_control std_msgs/String "data: 'START'" >/dev/null
sleep 1
check "game phase logged" grep -q "Game phase started." "$LOG/game_node.log"
check "param screen_param = phase2" param_is /game_node/screen_param phase2
check "/difficulty 'easy' in phase2 -> False" service_is /difficulty "change_difficulty: 'easy'" "success: False"
check "rejection reason logged" grep -q "can only change in phase1" "$LOG/game_node.log"

echo "== Live rover color (change_player_color is re-read every second)"
rosparam set /game_node/change_player_color 3; sleep 1.5
check "color 3 -> blue" grep -q "Rover color changed to blue (3)." "$LOG/game_node.log"
rosparam set /game_node/change_player_color 7; sleep 1.5
check "invalid color 7 warned and ignored" grep -q "Invalid ~change_player_color value 7" "$LOG/game_node.log"
rosparam set /game_node/change_player_color 1; sleep 1.5
check "color 1 -> red" grep -q "Rover color changed to red (1)." "$LOG/game_node.log"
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
check "param screen_param = phase3" param_is /game_node/screen_param phase3
check "/user_score of tester = 100 (first game is the record)" service_is /user_score "username: 'tester'" "score: 100"
check "/user_score of an unknown user still -1" service_is /user_score "username: 'nobody'" "score: -1"
check "result_game_node printed the percentage" grep -q "Best score of 'tester' = 100% of the all-time high score." "$LOG/result_game_node.log"
check "/difficulty in phase3 -> False" service_is /difficulty "change_difficulty: 'easy'" "success: False"

echo "== RESTART and QUIT"
rostopic pub -1 /keyboard_control std_msgs/String "data: 'RESTART'" >/dev/null
sleep 1
check "back to the welcome phase" bash -c "[ \$(grep -c 'Welcome phase started.' '$LOG/game_node.log') -ge 2 ]"
check "param screen_param = phase1 again" param_is /game_node/screen_param phase1
check "/difficulty after RESTART -> True" service_is /difficulty "change_difficulty: 'medium'" "success: True"
rostopic pub -1 /keyboard_control std_msgs/String "data: 'QUIT'" >/dev/null
sleep 2
check "game_node closed cleanly" grep -q "game_node closed cleanly." "$LOG/game_node.log"


echo "== Launch file (parsed, not started: info_user_node needs a terminal)"
check "launch file lists the 4 nodes" bash -c "[ \$(roslaunch --nodes robot_info robot_info.launch | grep -c -E '^/(game|control|result_game|info_user)_node$') -eq 4 ]"
check "launch arg player_color reaches game_node" bash -c "roslaunch --dump-params robot_info robot_info.launch player_color:=3 | grep -q '/game_node/change_player_color: 3'"
check "info_user_node is started in xterm" grep -q 'launch-prefix="xterm' "$WS/src/robot_info/launch/robot_info.launch"

echo
echo "Logs in $LOG"
echo "RESULT: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]

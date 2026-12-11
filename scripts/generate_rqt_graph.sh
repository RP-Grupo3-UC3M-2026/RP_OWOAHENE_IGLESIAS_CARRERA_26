#!/usr/bin/env bash
# Generates docs/rqt_graph.png (+ .dot) from the REAL running system, with the same code rqt_graph uses
# (rqt_graph.dotcode.RosGraphDotcodeGenerator, "Nodes/Topics (all)" view, debug topics hidden).
# Everything runs headless (SDL dummy video driver): roscore, the 4 ROS1 nodes (info_user_node is fed
# a test player through stdin), the dynamic_bridge (source-built one if ~/bridge_ws exists) and
# info_ros2_node, so the bridge node appears in the ROS1 graph.
# Usage (from anywhere, after building ros1_ws and ros2_ws):  bash scripts/generate_rqt_graph.sh
set -u
set -m  # each background process in its own process group (clean shutdown)
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BRIDGE_WS="${BRIDGE_WS:-$HOME/bridge_ws}"
ROS1_SETUP="source /opt/ros/noetic/setup.bash && source '$REPO/ros1_ws/devel/setup.bash'"
ROS2_SETUP="source /opt/ros/foxy/setup.bash && source '$REPO/ros2_ws/install/setup.bash'"
BRIDGE_SETUP="$ROS1_SETUP && $ROS2_SETUP"
[ -f "$BRIDGE_WS/install/local_setup.bash" ] && BRIDGE_SETUP="$BRIDGE_SETUP && source '$BRIDGE_WS/install/local_setup.bash'"
TMP="$(mktemp -d)"; PIDS=()

clean_env() {  # clean_env "<setup>" "<command>": fresh environment without ~/.bashrc
  env -i HOME="$HOME" PATH=/usr/local/bin:/usr/bin:/bin TERM="${TERM:-xterm}" ROS_HOME="$TMP" \
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYTHONUNBUFFERED=1 \
    ${ROS_DOMAIN_ID:+ROS_DOMAIN_ID=$ROS_DOMAIN_ID} bash --norc -c "$1 && $2"
}
start() { clean_env "$2" "exec $3" >"$TMP/$1.log" 2>&1 & PIDS+=($!); }
cleanup() { for pid in "${PIDS[@]}"; do kill -INT -- "-$pid" 2>/dev/null; done; sleep 2
            for pid in "${PIDS[@]}"; do kill -KILL -- "-$pid" 2>/dev/null; done; wait 2>/dev/null; }
trap cleanup EXIT

if clean_env "$ROS1_SETUP" "rostopic list" >/dev/null 2>&1; then
  echo "A roscore is already running: stop it first (the graph must only contain this system)."; exit 1
fi
echo "Starting the whole system headless (logs in $TMP)..."
start roscore "$ROS1_SETUP" "roscore"; sleep 4
start game_node "$ROS1_SETUP" "rosrun robot_info game_node.py"
start control_node "$ROS1_SETUP" "rosrun robot_info control_node.py"
start result_game_node "$ROS1_SETUP" "rosrun robot_info result_game_node.py"
start bridge "$BRIDGE_SETUP" "ros2 run ros1_bridge dynamic_bridge --bridge-all-topics"
start info_ros2_node "$ROS2_SETUP" "ros2 run robot_info2 robot_info2_node"
sleep 5
start info_user_node "$ROS1_SETUP" "rosrun robot_info info_user_node.py < <(printf 'Graph Pilot\ngraph\n21\nmedium\n')"
sleep 8

clean_env "$ROS1_SETUP" "python3 - '$REPO/docs/rqt_graph.dot'" <<'EOF'
"""Build the rqt_graph dot code of the running ROS1 graph and save it."""
import sys
import rosgraph.impl.graph
from qt_dotgraph.pydotfactory import PydotFactory
from rqt_graph.dotcode import NODE_TOPIC_ALL_GRAPH, RosGraphDotcodeGenerator

graph = rosgraph.impl.graph.Graph()
graph.set_master_stale(5.0)
graph.set_node_stale(5.0)
graph.update()
dotcode = RosGraphDotcodeGenerator().generate_dotcode(
    rosgraphinst=graph, ns_filter='/', topic_filter='/', graph_mode=NODE_TOPIC_ALL_GRAPH,
    dotcode_factory=PydotFactory(), orientation='LR', quiet=True)  # quiet = "Hide: Debug" (/rosout)
with open(sys.argv[1], 'w') as dot_file:
    dot_file.write(dotcode)
print('rqt_graph dot code written to', sys.argv[1])
EOF
dot -Tpng -Gdpi=110 "$REPO/docs/rqt_graph.dot" -o "$REPO/docs/rqt_graph.png" && echo "Image: $REPO/docs/rqt_graph.png"

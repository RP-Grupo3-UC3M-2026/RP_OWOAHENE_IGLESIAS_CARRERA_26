# robotinfo_msgs (ROS1 Noetic)

Custom interfaces of the Mars Rover game (names from Part II of the assignment).

| File | Definition | Used by |
|---|---|---|
| `msg/GameUserMsg.msg` | `string name` · `string username` · `int64 age` | topic `/user_information` |
| `srv/GetUserScore.srv` | `string username` → `int64 score` | service `/user_score` |
| `srv/SetGameDifficulty.srv` | `string change_difficulty` → `bool success` | service `/difficulty` |

```bash
source /opt/ros/noetic/setup.bash
cd ros1_ws && catkin_make && source devel/setup.bash
rosmsg show robotinfo_msgs/GameUserMsg
rossrv show robotinfo_msgs/GetUserScore
rossrv show robotinfo_msgs/SetGameDifficulty
```

Its ROS2 twin is `ros2_ws/src/robot_info_msgs` (EXTRA), paired through `ros1_bridge` mapping rules.

cmake_minimum_required(VERSION 3.5)
project(robot_info_msgs)

# ROS2 twin of the ROS1 package robotinfo_msgs (same .msg/.srv definitions).
# mapping_rules.yaml tells ros1_bridge that robotinfo_msgs (ROS1) == robot_info_msgs (ROS2).

find_package(ament_cmake REQUIRED)
find_package(rosidl_default_generators REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "msg/GameUserMsg.msg"
  "srv/GetUserScore.srv"
  "srv/SetGameDifficulty.srv"
)

# ros1_bridge looks for the mapping rules in the package share directory
install(FILES mapping_rules.yaml DESTINATION share/${PROJECT_NAME})

ament_export_dependencies(rosidl_default_runtime)
ament_package()

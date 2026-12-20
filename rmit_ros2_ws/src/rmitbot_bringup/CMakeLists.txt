cmake_minimum_required(VERSION 3.8)
project(rmitbot_bringup)

find_package(ament_cmake REQUIRED)
# [NOTE] Python scripts need to install(PROGRAMS) or ros2 launch can't find them (we have to rebuild it whenever we are adding/updating anything).
install(
  DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME}
)


ament_package()
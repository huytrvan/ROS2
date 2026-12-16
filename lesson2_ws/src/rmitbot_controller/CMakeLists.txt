cmake_minimum_required(VERSION 3.8)
project(rmitbot_controller)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME}
)

# Keyboard teleop with lift keys (r / f)
install(
  PROGRAMS scripts/rmitbot_teleop_keyboard.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()

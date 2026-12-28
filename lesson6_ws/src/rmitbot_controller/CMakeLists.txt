cmake_minimum_required(VERSION 3.8)
project(rmitbot_controller)

find_package(ament_cmake REQUIRED)

install(
  DIRECTORY launch config
  DESTINATION share/${PROJECT_NAME}
)

# [NOTE] Python scripts need to install(PROGRAMS), else ros2 launch can't find them (we have to rebuild it whenever we are adding/updating anything).
install(
  PROGRAMS scripts/rmitbot_teleop_keyboard.py scripts/lift_ramp.py scripts/rmitbot_teleop_joy_lift.py scripts/accel_limit.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()

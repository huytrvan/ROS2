#! /usr/bin/env bash

# Clean rebuild of one lesson workspace. Works from any folder:
#   bash run_colcon.bash --lesson 3       lesson3_ws   (short form: run_colcon.bash 3)
#   bash run_colcon.bash --lesson rmit    rmit_ros2_ws
#   bash run_colcon.bash --lesson lab     ed3_lab_ws
# With no argument it builds the lessonN_ws folder you are standing in, as before:
#   cd lesson3_ws && source ../run_colcon.bash

run_colcon() {
  local repo ws="" name=""
  repo="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

  case "${1:-}" in
    "")          ;;
    -l|--lesson) name="${2:-}"
                 if [ -z "$name" ]; then echo "ERROR: --lesson needs a value: 1 to 10, rmit or lab"; return 1; fi ;;
    -h|--help)   echo "Usage: run_colcon.bash [--lesson 1-10|rmit|lab]   (no argument: the lessonN_ws you are in)"; return 0 ;;
    -*)          echo "ERROR: unknown option $1 (use --lesson 3)"; return 1 ;;
    *)           name="$1" ;;
  esac

  # Check the name before killing or deleting anything
  if [ -n "$name" ]; then
    case "$name" in
      rmit) ws="$repo/rmit_ros2_ws" ;;
      lab)  ws="$repo/ed3_lab_ws" ;;
      *)    ws="$repo/lesson${name}_ws" ;;
    esac
    if [[ ! "$name" =~ ^([0-9]+|rmit|lab)$ ]] || [ ! -d "$ws/src" ]; then
      echo "ERROR: no lesson '$name' (use 1 to 10, rmit or lab)"
      return 1
    fi
  fi

  # Kill every rviz and gazebo processes to prevent old/ new cross-talking
  # which would create issuess during debug.
  pkill -f "gz sim"; sleep 2; pgrep -af "gz sim|spawner|rviz2|robot_state_publisher" | cut -c1-100

  # No lesson given: stop if not inside a "lessonN_ws" folder containing a src/ directory
  if [ -z "$ws" ]; then
    if [[ ! "$(basename "$PWD")" =~ ^lesson[0-9]+_ws$ ]] || [ ! -d "$PWD/src" ]; then
      echo "ERROR: give a lesson (run_colcon.bash --lesson 3) or run this from inside a lessonN_ws folder (current: $PWD)"
      return 1
    fi
    ws="$PWD"
  fi

  echo "Building $ws"
  rm -rf "${ws:?}/build" "${ws:?}/install" "${ws:?}/log"
  if [ -f /opt/ros/jazzy/setup.bash ]; then
    source /opt/ros/jazzy/setup.bash
  fi
  # colcon builds the folder it runs in; the ( ) keeps your terminal where it was
  (cd "$ws" && colcon build --symlink-install)
}

run_colcon "$@"

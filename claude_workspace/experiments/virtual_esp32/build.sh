#!/usr/bin/env bash
# build.sh FIRMWARE_DIR OUT_FILE: compile Harry's firmware for this PC with the pretend hardware in mock/
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
g++ -std=c++17 -O1 -w -pthread -I"$HERE/mock" -I"$1/include" "$HERE/esp32.cpp" "$1"/src/{main,MySerial,MyEncoder,MyController,MyMotor,MyMotorChannel}.cpp -lutil -o "$2"

#pragma once
#include <cstdint>
int64_t encoderCount(int pinA);
struct ESP32Encoder {
  int pin = 0; int64_t zero = 0;
  void attachFullQuad(int a, int) { pin = a; }
  void setCount(int64_t c) { zero = encoderCount(pin) - c; }
  int64_t getCount() { return encoderCount(pin) - zero; }
};

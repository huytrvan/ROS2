// Stand-in for the ESP32: just enough Arduino for Harry's firmware to run on a PC (see esp32.cpp).
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>
typedef uint8_t byte;
#define PI 3.1415926535897932384626433832795
#define LOW 0
#define HIGH 1
#define OUTPUT 1
using std::abs;
unsigned long millis();
unsigned long micros();
inline void pinMode(int, int) {}
inline void digitalWrite(int, int) {}
inline bool ledcAttach(int, int, int) { return true; }
void ledcWrite(int pin, int duty);
struct SerialPort {
  void begin(long) {}
  operator bool() const { return true; }
  int available();
  int read();
  void print(const std::string &s);
  void print(char c) { print(std::string(1, c)); }
  void print(const char *s) { print(std::string(s)); }
  void print(double v, int digits = 2) { char b[40]; snprintf(b, sizeof b, "%.*f", digits, v); print(std::string(b)); }
  template <class T> void println(T v) { print(v); print("\r\n"); }
};
extern SerialPort Serial;

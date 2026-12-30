// A pretend ESP32: Harry's own firmware (main, MySerial, MyEncoder, MyController, MyMotor) with simulated motors, wheels and IMU.
// It opens a virtual serial port and links it to argv[1]. Every 20 ms it writes to argv[2]: time, 4 targets, 4 true wheel speeds, true x y yaw.
// Commands on standard input: "letters" (one line with a letter in place of a number), "short" (one line with numbers missing), "half" (stops in the middle of a line), "silent" (sends nothing any more), "back" (sends again), "spin 0" (somebody turns wheel 0 forward), "carry 1.57" (somebody lifts it and turns it, rad), "power 0" / "power 1" (emergency stop: only the motors lose power, the wheels roll out), "block 2" (wheel 2 cannot turn, -1 = free), "friction 0.15" (a standing wheel needs 15% power to start).
#include <Arduino.h>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <fcntl.h>
#include <fstream>
#include <iostream>
#include <poll.h>
#include <pty.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <thread>
#include <unistd.h>
#include "MySetup.h"
extern MotorChannel frontLeftMotor, frontRightMotor, rearLeftMotor, rearRightMotor;
void setup(); void loop();
SerialPort Serial;
double quat[4] = {0, 0, 0, 1}, gyr[3] = {0, 0, 0}, acc[3] = {0, 0, 9.81};
bool IMUBegin() { return true; }
void IMUGetData() {}
static const WheelPins *P[4] = {&frontLeftPins, &frontRightPins, &rearLeftPins, &rearRightPins};    // FL FR RL RR
static double duty[64], th[4], w[4], X, Y, A; static int port, spin = -1; static std::atomic<int> power{1}, block{-1}; static std::atomic<double> friction{0}; static std::atomic<double> carry{0}; static std::atomic<bool> silent{false}, letters{false}, cut{false}, half{false};
static auto T0 = std::chrono::steady_clock::now();
unsigned long micros() { return std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now() - T0).count(); }
unsigned long millis() { return micros() / 1000; }
void ledcWrite(int pin, int d) { duty[pin] = d; }
int64_t encoderCount(int pinA) { for (int i = 0; i < 4; i++) if (P[i]->encoderA == pinA) return llround(floor(th[i] / (2 * PI) * 330 * 4)); return 0; }
int SerialPort::available() { pollfd f{port, POLLIN, 0}; return poll(&f, 1, 0) > 0 && (f.revents & POLLIN); }
int SerialPort::read() { char c; return ::read(port, &c, 1) == 1 ? c : -1; }
void SerialPort::print(const std::string &s) {
  if (silent) return;
  std::string o = s; if (letters && s == "\t") { letters = false; o = "\tx"; } if (cut && s == "\t") { cut = false; o = ">\r\n<"; }
  if (half && s == "\t") { half = false; silent = true; return; }
  if (::write(port, o.data(), o.size()) < 0) {}
}
static void wheels(double dt) {                                                       // motor: 34 rad/s at full power, follows in about 0.1 s
  for (int i = 0; i < 4; i++) { double goal = spin == i ? 3.0 : (duty[P[i]->motorA] - duty[P[i]->motorB]) / 4096 * 34; if (fabs(goal) < friction * 34 && fabs(w[i]) < 0.05) goal = 0; w[i] += power || spin == i ? (goal - w[i]) * dt / 0.1 : -w[i] * dt / 0.25; if (i == block) w[i] = 0; th[i] += w[i] * dt; }
  const double r = 0.0485, k = 0.2805; double vx = r / 4 * (w[0] + w[1] + w[2] + w[3]), vy = r / 4 * (-w[0] + w[1] + w[2] - w[3]), wz = r / 4 / k * (-w[0] + w[1] - w[2] + w[3]);
  X += (vx * cos(A) - vy * sin(A)) * dt; Y += (vx * sin(A) + vy * cos(A)) * dt; double c = std::clamp(carry.load(), -1.0 * dt, 1.0 * dt); carry = carry - c; A += wz * dt + c;
  gyr[2] = wz + c / dt + (rand() / (double)RAND_MAX - 0.5) * 0.004; quat[2] = sin(A / 2); quat[3] = cos(A / 2);
}
int main(int, char **a) {
  int other; char name[100]; openpty(&port, &other, name, nullptr, nullptr); termios t; tcgetattr(other, &t); cfmakeraw(&t); tcsetattr(other, TCSANOW, &t);
  unlink(a[1]); if (symlink(name, a[1])) return 1;
  std::thread([] { std::string s; while (std::getline(std::cin, s)) { if (s == "letters") letters = true; if (s == "short") cut = true; if (s == "half") half = true; if (s == "silent") silent = true; if (s == "back") silent = false; if (s.rfind("carry", 0) == 0) carry = std::stod(s.substr(5)); if (s.rfind("power", 0) == 0) power = std::stoi(s.substr(5)); if (s.rfind("block", 0) == 0) block = std::stoi(s.substr(5)); if (s.rfind("friction", 0) == 0) friction = std::stod(s.substr(8)); if (s.rfind("spin", 0) == 0) spin = std::stoi(s.substr(4)); } }).detach();
  std::thread([other] { while (true) { ioctl(other, TIOCNXCL); usleep(100000); } }).detach();      // LibSerial locks the port for others. A real USB port is free again when ROS closes it, this one not, because we hold it too
  std::ofstream log(a[2]); log << "t,FL,FR,RL,RR,wFL,wFR,wRL,wRR,x,y,yaw\n"; setup(); unsigned long last = micros(), saved = 0;
  MotorChannel *m[4] = {&frontLeftMotor, &frontRightMotor, &rearLeftMotor, &rearRightMotor};
  while (true) {
    unsigned long now = micros(); wheels((now - last) * 1e-6); last = now; loop();
    if (now - saved > 20000) { saved = now; log.precision(12), log << std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count() * 1.0 - 1.7e9; for (auto *c : m) log << ',' << c->getTarget(); for (double v : w) log << ',' << v; log << ',' << X << ',' << Y << ',' << A << std::endl; }
    std::this_thread::sleep_for(std::chrono::microseconds(200));
  }
}

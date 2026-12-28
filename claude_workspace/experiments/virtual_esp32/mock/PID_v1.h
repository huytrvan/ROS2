// Same formula as the br3ttb/PID library in its normal mode: P on the error, I summed and limited, D on the measurement.
#pragma once
#include <Arduino.h>
#define DIRECT 0
#define MANUAL 0
#define AUTOMATIC 1
class PID {
  double *in, *out, *set, kp, ki, kd, sum = 0, last = 0, lo = 0, hi = 255; unsigned long T = 100, t0 = 0;
public:
  PID(double *i, double *o, double *s, double p, double q, double d, int) : in(i), out(o), set(s), kp(p), ki(q), kd(d) {}
  void SetMode(int) { sum = *out; last = *in; }
  void SetOutputLimits(double a, double b) { lo = a; hi = b; }
  void SetSampleTime(int ms) { T = ms; }
  void SetTunings(double p, double i, double d) { kp = p; ki = i; kd = d; }
  bool Compute() {
    if (millis() - t0 < T) return false;
    double dt = T / 1000.0, e = *set - *in; sum = fmin(hi, fmax(lo, sum + ki * dt * e));
    *out = fmin(hi, fmax(lo, kp * e + sum - kd / dt * (*in - last))); last = *in; t0 = millis(); return true;
  }
};

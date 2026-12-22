// IMU check: is it a real ICM-20948 (3 gyro + 3 accel + 3 magnetometer axes), and what are its bias and noise?
// 22 Dec 2026. Pins as Harry's firmware (MySetup.h: SDA 21, SCL 22). Prints a report on the serial monitor.
//   1. I2C scan: which addresses answer (ICM-20948: 0x68 or 0x69 depending on the AD0 pin).
//   2. WHO_AM_I register 0x00 read directly (not through the library): 0xEA = ICM-20948. Other values name the chip.
//   3. Magnetometer AK09916 ID through the library (magWhoIAm): 0x48 0x09 expected. A fake or 6-axis part fails here.
//   4. Still test, 30 s: keep the board flat and still. Mean = bias, std = noise, per axis.
//   5. Move test, 20 s: turn the board slowly about every axis. An axis whose range stays near 0 is dead.
#include <Arduino.h>
#include <Wire.h>
#include <ICM_20948.h>

constexpr uint8_t SDA_PIN = 21, SCL_PIN = 22;
ICM_20948_I2C imu;

static const char *chipName(uint8_t id) {
  switch (id) {
    case 0xEA: return "ICM-20948 (9-axis: gyro, accel, magnetometer)";
    case 0x71: return "MPU-9250 (9-axis, older InvenSense part, not an ICM-20948)";
    case 0x73: return "MPU-9255 (9-axis, not an ICM-20948)";
    case 0x70: return "MPU-6500 (6-axis, no magnetometer)";
    case 0x68: return "MPU-6050 / MPU-9150 family (not an ICM-20948)";
    default:   return "unknown: not an ICM-20948";
  }
}

static uint8_t readReg(uint8_t addr, uint8_t reg) {
  Wire.beginTransmission(addr); Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return 0xFF;
  if (Wire.requestFrom(addr, (uint8_t)1) != 1) return 0xFF;
  return Wire.read();
}

struct Stat { double s = 0, ss = 0, mn = 1e9, mx = -1e9; long n = 0;
  void add(double v) { s += v; ss += v * v; n++; if (v < mn) mn = v; if (v > mx) mx = v; }
  double mean() const { return n ? s / n : 0; }
  double sd() const { return n > 1 ? sqrt(fmax(0, ss / n - mean() * mean())) : 0; } };

static void run(const char *title, uint32_t ms, Stat st[9]) {
  Serial.printf("\n%s (%lu s)...\n", title, (unsigned long)(ms / 1000));
  for (int i = 0; i < 9; i++) st[i] = Stat();
  uint32_t t0 = millis();
  while (millis() - t0 < ms) {
    if (imu.dataReady()) {
      imu.getAGMT();
      float v[9] = {imu.gyrX(), imu.gyrY(), imu.gyrZ(), imu.accX(), imu.accY(), imu.accZ(), imu.magX(), imu.magY(), imu.magZ()};
      for (int i = 0; i < 9; i++) st[i].add(v[i]);
    }
    delay(5);
  }
}

void setup() {
  Serial.begin(115200); delay(1500);
  Wire.begin(SDA_PIN, SCL_PIN); Wire.setClock(100000);
  Serial.println("\n=== IMU check ===\nI2C scan:");
  uint8_t addr = 0;
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) { Serial.printf("  device at 0x%02X\n", a); if (a == 0x68 || a == 0x69) addr = a; }
  }
  if (!addr) { Serial.println("No IMU at 0x68 / 0x69: check wiring, 3.3 V, SDA 21 / SCL 22."); return; }
  uint8_t id = readReg(addr, 0x00);   // after power-up register bank 0 is selected, WHO_AM_I is 0x00
  Serial.printf("WHO_AM_I at 0x%02X = 0x%02X -> %s\n", addr, id, chipName(id));
  if (id != 0xEA) { Serial.println("Stop: this is not an ICM-20948, the firmware's DMP code will not work with it."); return; }

  imu.begin(Wire, addr == 0x69 ? 1 : 0);
  Serial.printf("library begin(): %s\n", imu.statusString());
  ICM_20948_Status_e m = imu.magWhoIAm();
  Serial.printf("magnetometer AK09916 ID check: %s %s\n", imu.statusString(m),
                m == ICM_20948_Stat_Ok ? "(9-axis part: magnetometer present)" : "(no working magnetometer: 6-axis or a fake)");

  const char *nm[9] = {"gyro x dps", "gyro y dps", "gyro z dps", "acc x mg", "acc y mg", "acc z mg", "mag x uT", "mag y uT", "mag z uT"};
  Stat st[9];
  run("Still test: keep it flat and do not touch it", 30000, st);
  Serial.println("axis          mean (bias)    std (noise)");
  for (int i = 0; i < 9; i++) Serial.printf("  %-11s %12.4f %12.4f\n", nm[i], st[i].mean(), st[i].sd());
  double g = sqrt(st[3].mean() * st[3].mean() + st[4].mean() * st[4].mean() + st[5].mean() * st[5].mean());
  double b = sqrt(st[6].mean() * st[6].mean() + st[7].mean() * st[7].mean() + st[8].mean() * st[8].mean());
  Serial.printf("gravity |acc| = %.0f mg (expect ~1000)   |mag| = %.1f uT (Earth ~25-65 uT, more near motors/steel)\n", g, b);
  Serial.printf("gyro z bias %.4f dps -> %.1f deg of heading drift per minute if nothing corrects it\n", st[2].mean(), 60 * st[2].mean());
  Serial.printf("for ROS: angular_velocity variance z = %.3e (rad/s)^2\n", pow(st[2].sd() * PI / 180, 2));

  run("Move test: turn it slowly about every axis, both ways", 20000, st);
  Serial.println("axis          min          max     (an axis that barely changes is dead)");
  for (int i = 0; i < 9; i++) Serial.printf("  %-11s %10.2f %10.2f\n", nm[i], st[i].mn, st[i].mx);
  Serial.println("=== done ===");
}

void loop() {}

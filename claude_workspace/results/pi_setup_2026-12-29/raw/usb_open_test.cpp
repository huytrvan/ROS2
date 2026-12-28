// open_test old|new : opens /dev/esp32 like RmitbotInterface::on_activate() (old = d38a921, new = with a check), then counts good lines for 1 s
#include <libserial/SerialPort.h>
#include <chrono>
#include <iostream>
#include <string>
#include <thread>
#include <algorithm>
LibSerial::SerialPort arduino_; std::string port_ = "/dev/esp32";
double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

bool old_way() { arduino_.Open(port_); arduino_.SetBaudRate(LibSerial::BaudRate::BAUD_115200); return true; }

int attempts = 0;
bool new_way() {
  bool ready = false;
  for (int attempt = 1; attempt <= 5 && !ready; attempt++) {
    attempts = attempt;
    if (arduino_.IsOpen()) arduino_.Close();
    arduino_.Open(port_);
    arduino_.SetBaudRate(LibSerial::BaudRate::BAUD_115200);
    for (int i = 0; i < 10 && !ready; i++) {
      std::string line;
      try { arduino_.ReadLine(line, '\n', 200); } catch (...) {}
      ready = line.size() > 2 && line.front() == '<' && line.find('>') != std::string::npos;
    }
  }
  return ready;
}

int main(int, char **v) {
  double t = now(); bool ok = std::string(v[1]) == "new" ? new_way() : old_way(); double opened = now() - t;
  int good = 0, bad = 0; double longest = 0; t = now();
  while (now() - t < 1.0) {
    std::string m; double a = now();
    if (!arduino_.IsDataAvailable()) { std::this_thread::sleep_for(std::chrono::milliseconds(5)); continue; }
    try { arduino_.ReadLine(m, '\n', 100); } catch (...) {}
    longest = std::max(longest, now() - a);
    (m.size() > 2 && m.front() == '<' && m.find('>') != std::string::npos) ? good++ : bad++;
  }
  std::cout << good << " good, " << bad << " bad lines, ready=" << ok << ", attempts " << attempts << ", opening took " << opened << " s, longest read " << longest << " s" << std::endl;
  t = now(); arduino_.Close(); std::cerr << "";
  return good >= 7 ? 0 : 1;
}

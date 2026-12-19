// Servo de mentira: le avisa a Python cada pulso y cada vez que se sujeta o se suelta.
#pragma once
#include "Arduino.h"

class Servo {
  int pin = -1, us = 1500;
 public:
  uint8_t attach(int p, int, int) {
    pin = p;
    alServo(1, pin, us, ahoraUs / 1000.0);
    return 1;
  }
  void detach() {
    if (pin >= 0) alServo(2, pin, 0, ahoraUs / 1000.0);
    pin = -1;
  }
  void writeMicroseconds(int v) {                    // antes de attach solo lo recuerda, como la librería real
    us = v;
    if (pin >= 0) alServo(0, pin, us, ahoraUs / 1000.0);
  }
};

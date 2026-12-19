#include "Arduino.h"
#include "Wire.h"

SerialHost Serial;
WireHost Wire;
void setup();
void loop();

int main() {
  setup();
  for (;;) {
    loop();
    usleep(500);
  }
}

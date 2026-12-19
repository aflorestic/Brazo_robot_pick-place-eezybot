// Servo de mentira que además vigila errores reales: escribir a un servo suelto
// o mandar un pulso fuera de 500–2400 µs termina el programa con un error.
#pragma once
#include "Arduino.h"

class Servo {
  bool conectado = false;
 public:
  uint8_t attach(int, int, int) { conectado = true; return 1; }
  void detach() { conectado = false; }
  bool attached() { return conectado; }
  void writeMicroseconds(int us) {
    if (!conectado) { fprintf(stderr, "ERROR: write a un servo sin attach\n"); exit(3); }
    if (us < 500 || us > 2400) { fprintf(stderr, "ERROR: pulso fuera de rango %d us\n", us); exit(4); }
  }
};

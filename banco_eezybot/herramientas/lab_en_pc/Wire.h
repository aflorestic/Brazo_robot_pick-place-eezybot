// Bus I2C de mentira para la rama del ESP8266 de firmware/lab_dinamica (compilada con -DUSAR_PCA9685=1).
// Hace de dos aparatos y le pasa todo a Python, igual que Servo.h y analogRead en la rama del UNO:
//   - PCA9685 en 0x40: cada canal escrito se avisa como un servo en el "pin" 100 + canal
//     (sujeto al recibir el primer pulso, suelto con el bit "siempre apagado").
//   - ADS1115 en 0x48: la entrada N pide la lectura a Python como canal N - 1 (A1 brazo -> 0,
//     A2 antebrazo -> 1, los mismos de la rama del UNO), en mV. Si Python da menos de 0, no contesta.
#pragma once
#include "Arduino.h"

class WireLab {
  uint8_t dir = 0, bytes[6] = {0}, n = 0;
  uint8_t registro = 0, entrada = 0, leidos = 2;
  int16_t respuesta = 0;
  bool contesta = true, sujeto[16] = {false};

 public:
  void begin() {}
  void beginTransmission(uint8_t d) { dir = d; n = 0; }
  void write(uint8_t b) { if (n < 6) bytes[n++] = b; }
  uint8_t endTransmission() {
    avanzar(100);                                   // ~100 µs por mensaje a 400 kHz
    if (dir == 0x40) {
      if (n == 5 && bytes[0] >= 0x06 && bytes[0] < 0x06 + 64) {
        int canal = (bytes[0] - 0x06) / 4, pin = 100 + canal;
        uint16_t off = (uint16_t)(bytes[3] | (bytes[4] << 8));
        if (off & 0x1000) {
          if (sujeto[canal]) alServo(2, pin, 0, ahoraUs / 1000.0);
          sujeto[canal] = false;
        } else {
          int us = (int)(off * 20000.0 / 4096.0 + 0.5);
          alServo(sujeto[canal] ? 0 : 1, pin, us, ahoraUs / 1000.0);
          sujeto[canal] = true;
        }
      }
      return 0;
    }
    if (dir != 0x48) return 2;                      // nadie en esa dirección
    if (n >= 1) registro = bytes[0];
    if (registro == 0x01 && n == 3) {
      uint16_t config = (uint16_t)((bytes[1] << 8) | bytes[2]);
      entrada = (uint8_t)(((config >> 12) & 0x7) - 4);
      int mv = alLeer(entrada - 1, ahoraUs / 1000.0);
      contesta = mv >= 0;
      respuesta = (int16_t)(mv * 8 > 32767 ? 32767 : mv * 8);
    }
    return contesta ? 0 : 2;
  }
  uint8_t requestFrom(uint8_t d, uint8_t cuantos) {
    if (d != 0x48 || registro != 0x00 || !contesta) return 0;
    leidos = 0;
    return cuantos;
  }
  int read() {
    uint8_t b = leidos == 0 ? (uint8_t)((uint16_t)respuesta >> 8) : (uint8_t)(respuesta & 0xFF);
    leidos++;
    return b;
  }
};
extern WireLab Wire;

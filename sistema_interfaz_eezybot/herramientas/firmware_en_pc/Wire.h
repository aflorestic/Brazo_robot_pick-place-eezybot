// Imitación del bus I2C para probar en la computadora la lectura del ADS1115 (firmware con -DUSAR_ADS1115=1).
// Hace de un ADS1115 en 0x48 cuya entrada N mide (1000 + 100·N) mV, y de nadie más: otra dirección no contesta.
// Con -DSIN_ADS el ADS1115 tampoco contesta (para probar ERR NOSENSOR).
#pragma once
#include <stdint.h>

class WireHost {
  uint8_t dir = 0, bytes[3] = {0, 0, 0}, n = 0;
  uint8_t registro = 0, canal = 0;
  int16_t respuesta = 0;
  uint16_t config = 0x8583;
  uint8_t leidos = 2;

  bool hayAds(uint8_t d) const {
#ifdef SIN_ADS
    (void)d;
    return false;
#else
    return d == 0x48;
#endif
  }

 public:
  void begin() {}
  void beginTransmission(uint8_t d) { dir = d; n = 0; }
  void write(uint8_t b) { if (n < 3) bytes[n++] = b; }
  uint8_t endTransmission() {
    if (!hayAds(dir)) return 2;   // "dirección sin respuesta"
    if (n >= 1) registro = bytes[0];
    if (registro == 0x01 && n == 3) {
      config = (uint16_t)((bytes[1] << 8) | bytes[2]) | 0x8000;   // OS = 1: la conversión ya terminó
      canal = (uint8_t)(((config >> 12) & 0x7) - 4);
      respuesta = (int16_t)((1000 + 100 * canal) * 8);   // 0,125 mV por cuenta
    }
    return 0;
  }
  uint8_t requestFrom(uint8_t d, uint8_t cuantos) {
    if (!hayAds(d) || registro > 0x01) return 0;
    leidos = 0;
    return cuantos;
  }
  // Registro 0: la conversión. Registro 1: la última configuración escrita (con su MUX), con OS = 1.
  int read() {
    uint16_t valor = registro == 0x01 ? config : (uint16_t)respuesta;
    uint8_t b = leidos == 0 ? (uint8_t)(valor >> 8) : (uint8_t)(valor & 0xFF);
    leidos++;
    return b;
  }
};
extern WireHost Wire;

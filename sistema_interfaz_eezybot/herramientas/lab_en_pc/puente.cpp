// Funciones que Python llama (ctypes) para correr el firmware.
#include "Arduino.h"
#include "Wire.h"

AlServo alServo;
AlLeer alLeer;
double ahoraUs = 0, topeUs = 0;
std::deque<std::pair<double, char>> entrada;
std::string salida;
SerialPC Serial;
WireLab Wire;
void setup();
void loop();

extern "C" {
void pc_conectar(AlServo s, AlLeer l) { alServo = s; alLeer = l; }
// Programa texto que llega por USB dentro de en_ms milisegundos.
void pc_enviar(const char *texto, double en_ms) {
  for (; *texto; texto++) entrada.push_back({ahoraUs + en_ms * 1000.0, *texto});
}
// 0 = setup, 1 = una vuelta de loop. Devuelve 1 si terminó y 0 si se pasó del tiempo máximo.
int pc_correr(int que, double tope_ms) {
  topeUs = ahoraUs + tope_ms * 1000.0;
  try {
    if (que == 0) setup(); else loop();
    return 1;
  } catch (const std::runtime_error &) {
    return 0;
  }
}
const char *pc_salida() { static std::string s; s.swap(salida); salida.clear(); return s.c_str(); }
double pc_ahora_ms() { return ahoraUs / 1000.0; }
}

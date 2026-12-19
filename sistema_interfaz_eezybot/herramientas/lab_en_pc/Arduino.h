// Arduino de mentira para correr firmware/lab_dinamica en la computadora (ver lab_en_pc.py).
// El reloj es virtual: solo avanza cuando el firmware lo consulta o usa el ADC, así un ensayo de 5 s
// tarda milisegundos y siempre da lo mismo. Los servos y los potenciómetros los pone Python.
#pragma once
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <deque>
#include <stdexcept>
#include <string>
#include <utility>

#define F(x) (x)
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define constrain(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))

const int A0 = 14, A1 = 15;

// Lo que pone Python. 'evento': 0 = pulso (valor en µs), 1 = servo sujeto, 2 = servo suelto.
typedef void (*AlServo)(int evento, int pin, int valor, double t_ms);
typedef int (*AlLeer)(int canal, double t_ms);
extern AlServo alServo;
extern AlLeer alLeer;
extern double ahoraUs, topeUs;
extern std::deque<std::pair<double, char>> entrada;   // (instante en µs, byte) que llega por USB
extern std::string salida;

inline void avanzar(double us) {
  ahoraUs += us;
  if (ahoraUs > topeUs) throw std::runtime_error("el firmware no terminó a tiempo");
}
inline unsigned long millis() { avanzar(20); return (unsigned long)(ahoraUs / 1000.0); }
inline void delay(unsigned long ms) { avanzar(ms * 1000.0); }
inline void yield() {}
inline int analogRead(int pin) { avanzar(112); return alLeer(pin - A0, ahoraUs / 1000.0); }

class SerialPC {
  template <class... T> void f(const char *formato, T... v) {
    char b[64];
    snprintf(b, sizeof b, formato, v...);
    salida += b;
  }
 public:
  void begin(long) {}
  int available() { avanzar(1); return !entrada.empty() && entrada.front().first <= ahoraUs; }
  int read() {
    if (!available()) return -1;
    char c = entrada.front().second;
    entrada.pop_front();
    return (unsigned char)c;
  }
  void print(const char *s) { salida += s; }
  void print(char c) { salida += c; }
  void print(int v) { f("%d", v); }
  void print(unsigned long v) { f("%lu", v); }
  void print(double v, int decimales) { f("%.*f", decimales, v); }
  void println() { salida += '\n'; }
  template <class... T> void println(T... v) { print(v...); println(); }
};
extern SerialPC Serial;

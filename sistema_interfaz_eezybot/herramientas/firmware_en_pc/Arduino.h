// Imitación mínima del núcleo de Arduino para compilar y correr el firmware en la computadora.
// Serial lee de la entrada estándar y escribe en la salida estándar; millis() usa el reloj real.
#pragma once
#include <ctype.h>
#include <fcntl.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define F(x) (x)
#define constrain(x, lo, hi) ((x) < (lo) ? (lo) : ((x) > (hi) ? (hi) : (x)))
#ifndef min
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#endif

inline unsigned long millis() {
  static struct timespec t0;
  static bool iniciado = false;
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  if (!iniciado) { t0 = t; iniciado = true; }
  return (unsigned long)((t.tv_sec - t0.tv_sec) * 1000 + (t.tv_nsec - t0.tv_nsec) / 1000000);
}

inline unsigned long micros() {
  static struct timespec t0;
  static bool iniciado = false;
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  if (!iniciado) { t0 = t; iniciado = true; }
  return (unsigned long)((t.tv_sec - t0.tv_sec) * 1000000 + (t.tv_nsec - t0.tv_nsec) / 1000);
}

class SerialHost {
  int pendiente = -1;
 public:
  void begin(long) {
    fcntl(0, F_SETFL, fcntl(0, F_GETFL) | O_NONBLOCK);
    setvbuf(stdout, NULL, _IOLBF, 0);
  }
  int available() {
    if (pendiente >= 0) return 1;
    unsigned char c;
    if (::read(0, &c, 1) == 1) { pendiente = c; return 1; }
    return 0;
  }
  int read() {
    if (!available()) return -1;
    int c = pendiente;
    pendiente = -1;
    return c;
  }
  void print(const char *s) { fputs(s, stdout); }
  void print(char c) { fputc(c, stdout); }
  void print(int v) { printf("%d", v); }
  void print(long v) { printf("%ld", v); }
  void print(unsigned int v) { printf("%u", v); }
  void print(double v, int decimales) { printf("%.*f", decimales, v); }
  void println() { printf("\n"); fflush(stdout); }
  void println(const char *s) { printf("%s\n", s); fflush(stdout); }
  void println(int v) { printf("%d\n", v); fflush(stdout); }
  void println(unsigned int v) { printf("%u\n", v); fflush(stdout); }
};
extern SerialHost Serial;

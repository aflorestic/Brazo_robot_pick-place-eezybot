/*
  Laboratorio de dinámica - EEZYbotARM MK1 - ESP8266 + PCA9685 + ADS1115, o Arduino UNO
  ---------------------------------------------------------------------------------------
  Dos placas, el mismo protocolo (se elige solo al compilar, ver "Placa" más abajo):
    - ESP8266 (NodeMCU o Wemos D1 mini), el robot real: servos por el PCA9685 (I2C 0x40, canales
      base 0, brazo 1, antebrazo 2, pinza 3) y potenciómetros por el ADS1115 (I2C 0x48): brazo en
      su entrada A1 y antebrazo en A2. Las lecturas van en mV (0 a 4096).
    - Arduino UNO: servos en pines directos y potenciómetros en A0 (brazo) y A1 (antebrazo) del UNO.
      Las lecturas van en cuentas del ADC (0 a 1023).

  Ejecuta una trayectoria quíntica coordinada en los 4 servos y, en el mismo tic de 20 ms,
  lee los potenciómetros del brazo y del antebrazo. Cada tic imprime una línea:

      D,<tiempo_ms>,<ref1>,<ref2>,<ref3>,<ref4>,<adc_brazo>,<adc_antebrazo>

  (referencias en grados de servo). En la PC: .venv/bin/python -m dinamica capturar

  Comandos (115200 baudios, una línea cada uno):
    PING                         -> PONG
    MOVE s1 s2 s3 s4             -> mueve despacio (30 grados/s) a esos grados de servo, OK al llegar
    TRAY T a1 a2 a3 a4 b1 b2 b3 b4
                                 -> va despacio a (a1..a4), espera 1 s y ejecuta la quíntica hasta
                                    (b1..b4) en T milisegundos. Termina con FIN.
    CAL                          -> imprime "ADC <brazo> <antebrazo>" cada 100 ms hasta recibir cualquier tecla
    STOP                         -> suelta los servos (también: cualquier byte durante un movimiento)
    ENABLE                       -> vuelve a sujetarlos en la última posición
    PID kp ki kd adc1 ang1 adc2 ang2
                                 -> enciende la corrección del antebrazo en TRAY (arranca apagada).
                                    adc1 y adc2: lecturas del antebrazo con su servo en ang1 y ang2 grados
    PID OFF                      -> la apaga

  PID del antebrazo (solo durante TRAY): cada 20 ms lee el potenciómetro del antebrazo y manda
      orden = referencia + kp*error + ki*integral + kd*derivada
  La corrección nunca pasa de 15 grados y la orden nunca sale de los límites del antebrazo (110 a 180) ni del
  codo (antebrazo + brazo entre 210 y 327), los de config/calibracion.json. Con el PID encendido, MOVE y
  TRAY también rechazan destinos con el antebrazo fuera de 110 a 180, la línea D trae al final la orden
  del antebrazo y TRAY sigue corrigiendo 3 s después de llegar. Si el sensor da una lectura imposible,
  suelta los servos y responde "ERR SENSOR <adc>" (-1: el ADS1115 no contestó). Probado solo en
  simulación: python -m dinamica pid

  Seguridad: límites por servo, límite del codo (siempre, con o sin PID: "ERR LIMIT CODO 210 327"),
  velocidad máxima de la referencia y parada inmediata al recibir cualquier byte durante TRAY o MOVE.
  Con el PID apagado los límites por servo son más anchos que los de config/calibracion.json.
  Servos con fuente externa de 5 V, tierra común con la placa. Potenciómetros: el interno de cada
  servo, solo el cable del medio (cursor) a la placa. Con el ADS1115 alimentado con 3V3, ninguna
  entrada puede pasar de 3,3 V: medir antes con el multímetro (los de Alex daban de 0,5 a 2,4 V).
  El ESP8266 puede no reiniciarse al abrir el puerto: el PID puede seguir encendido de antes
  (PID OFF lo apaga).
*/

// ---------------------------------------------------------------- Placa
// 1 = servos por un PCA9685 y sensores por un ADS1115 · 0 = pines directos y ADC de la placa (UNO).
// Por defecto: 1 con el ESP8266 y 0 con el UNO. Para probar otra cosa: -DUSAR_PCA9685=0 al compilar.
#ifndef USAR_PCA9685
#if defined(ESP8266)
#define USAR_PCA9685 1
#else
#define USAR_PCA9685 0
#endif
#endif
#ifndef USAR_ADS1115
#define USAR_ADS1115 USAR_PCA9685
#endif
#if USAR_PCA9685 || USAR_ADS1115
#include <Wire.h>                                  // ESP8266: SDA D2, SCL D1
#endif
#if !USAR_PCA9685
#include <Servo.h>
#endif

const uint8_t N = 4;
#if USAR_PCA9685
const uint8_t CANALES[N] = {0, 1, 2, 3};          // canal del PCA9685: base, brazo, antebrazo, gripper
const uint8_t PCA_DIRECCION = 0x40;
#else
const uint8_t PINES[N] = {5, 3, 4, 2};            // base, brazo, antebrazo, gripper
#endif
const float LIM_MIN[N] = {0, 30, 30, 0};
const float LIM_MAX[N] = {180, 150, 180, 60};
const float HOME[N] = {90, 90, 150, 0};
const int PULSO_MIN_US = 500;
const int PULSO_MAX_US = 2400;
const unsigned long TICK_MS = 20;
const float VEL_LENTA = 30.0;                      // grados/s para MOVE y para ir a q0
const float VEL_MAX = 400.0;                       // grados/s: rechaza trayectorias más rápidas
const unsigned long T_MIN_MS = 500, T_MAX_MS = 20000;

// PID del antebrazo. Los mismos números están en dinamica/lab/pid.py (tests/test_pid.py los compara).
const uint8_t BRAZO = 1, ANTEBRAZO = 2;
const float KP_MAX = 5, KI_MAX = 5, KD_MAX = 0.1;  // ganancias más altas hacen oscilar el brazo
const float PID_CORRECCION_MAX = 15.0;             // grados: lo más que se aparta de la referencia
const float PID_INTEGRAL_MAX = 5.0;                // grados·s
const float PID_FILTRO_D = 0.4;                    // 1 = derivada sin filtrar
const float PID_ANT_MIN = 110, PID_ANT_MAX = 180;  // límites del antebrazo (config/calibracion.json)
const float CODO_MIN = 210, CODO_MAX = 327;        // límites de antebrazo + brazo: es la suma (desde la 1.3)
                                                   // porque los servos del hombro giran en sentidos opuestos
const unsigned long PID_COLA_MS = 3000;            // sigue corrigiendo este tiempo después de llegar
// Unidades del sensor: mV del ADS1115 o cuentas del ADC del UNO
#if USAR_ADS1115
const uint8_t ADS_DIRECCION = 0x48;                // ADDR a GND
const uint8_t ENTRADA_BRAZO = 1, ENTRADA_ANTEBRAZO = 2;   // A1 y A2 del ADS1115 (A0 es la base)
const int ADC_MAX = 4096;                          // mV (±4,096 V)
const int ADC_BORDE = 20;                          // mV pegada a 0 o al tope: cable cortado o en corto
const int ADC_CAL_MIN = 150;                       // mV que deben separar los dos puntos de calibración
#else
const int ADC_MAX = 1023;
const int ADC_BORDE = 5;                           // pegada a 0 o a 1023: cable cortado o en corto
const int ADC_CAL_MIN = 50;
#endif
// Lecturas imposibles del antebrazo
const float PID_MARGEN = 20;                       // grados fuera del recorrido del antebrazo
const float PID_SALTO_MAX = 15;                    // grados en 20 ms: el servo gira 12 como mucho
const float PID_LEJOS_QUIETO = 20, PID_LEJOS_MAX = 40;   // grados entre la referencia y lo medido

#if !USAR_PCA9685
Servo servos[N];
#endif
float pos[N];
bool sujetos = false;
bool pidActivo = false;
float kp = 0, ki = 0, kd = 0;
float calAdc = 0, calAng = 0, calGradosPorCuenta = 0;   // recta sensor del antebrazo -> grados de servo
float integral = 0, derivada = 0, medidoAntes = 0;
char linea[96];
uint8_t largo = 0;

// ---------------------------------------------------------------- salida a los servos
#if USAR_PCA9685
// Registros del PCA9685 (hoja de datos NXP), igual que en firmware/eezybot_fw.
const uint8_t PCA_MODE1 = 0x00, PCA_MODE2 = 0x01, PCA_LED0 = 0x06, PCA_PRESCALE = 0xFE;
const uint8_t PCA_PRESCALE_50HZ = 121;             // 25 MHz / (4096 · 50 Hz) - 1
const long PCA_PERIODO_US = 20000;

void pcaEscribir(uint8_t reg, uint8_t valor) {
  Wire.beginTransmission(PCA_DIRECCION);
  Wire.write(reg);
  Wire.write(valor);
  Wire.endTransmission();
}

void pcaCanal(uint8_t canal, uint16_t on, uint16_t off) {
  Wire.beginTransmission(PCA_DIRECCION);
  Wire.write((uint8_t)(PCA_LED0 + 4 * canal));
  Wire.write((uint8_t)(on & 0xFF));
  Wire.write((uint8_t)(on >> 8));
  Wire.write((uint8_t)(off & 0xFF));
  Wire.write((uint8_t)(off >> 8));
  Wire.endTransmission();
}

void iniciarPca() {
  pcaEscribir(PCA_MODE1, 0x10);                    // dormir para poder cambiar la frecuencia
  pcaEscribir(PCA_PRESCALE, PCA_PRESCALE_50HZ);
  pcaEscribir(PCA_MODE2, 0x04);                    // salidas totem-pole
  pcaEscribir(PCA_MODE1, 0x20);                    // despertar, auto-incremento
  delay(1);
  pcaEscribir(PCA_MODE1, 0xA0);                    // reiniciar el PWM
  for (uint8_t i = 0; i < N; i++) pcaCanal(CANALES[i], 0, 0x1000);   // todos sueltos hasta sujetar
}
#endif

void escribir(uint8_t i, float grados) {
  pos[i] = grados;
  long us = PULSO_MIN_US + (long)((grados / 180.0) * (PULSO_MAX_US - PULSO_MIN_US) + 0.5);
#if USAR_PCA9685
  // Suelto no se manda nada: solo se recuerda, como Servo antes de attach.
  if (sujetos) pcaCanal(CANALES[i], 0, (uint16_t)((us * 4096L + PCA_PERIODO_US / 2) / PCA_PERIODO_US));
#else
  servos[i].writeMicroseconds((int)us);
#endif
}

void sujetar() {
#if USAR_PCA9685
  sujetos = true;
  for (uint8_t i = 0; i < N; i++) escribir(i, pos[i]);
#else
  for (uint8_t i = 0; i < N; i++) {
    escribir(i, pos[i]);                            // fija el pulso antes de attach: sin salto
    servos[i].attach(PINES[i], PULSO_MIN_US, PULSO_MAX_US);
  }
  sujetos = true;
#endif
}

void soltar() {
#if USAR_PCA9685
  for (uint8_t i = 0; i < N; i++) pcaCanal(CANALES[i], 0, 0x1000);   // bit "siempre apagado": sin pulso
#else
  for (uint8_t i = 0; i < N; i++) servos[i].detach();
#endif
  sujetos = false;
}

// ---------------------------------------------------------------- potenciómetros
#if USAR_ADS1115
// Una lectura suelta del ADS1115: ±4,096 V (0,125 mV por cuenta), 860 lecturas/s (~1,2 ms).
const unsigned long ADS_ESPERA_MS = 2;

// mV de una entrada del ADS1115, o -1 si no contestó (es una lectura imposible: suelta los servos).
int leerSensor(uint8_t entrada) {
  uint16_t config = 0x8000 | ((uint16_t)(4 + entrada) << 12) | 0x0200 | 0x0100 | 0x00E0 | 0x0003;
  Wire.beginTransmission(ADS_DIRECCION);
  Wire.write((uint8_t)0x01);
  Wire.write((uint8_t)(config >> 8));
  Wire.write((uint8_t)(config & 0xFF));
  if (Wire.endTransmission() != 0) return -1;
  delay(ADS_ESPERA_MS);
  Wire.beginTransmission(ADS_DIRECCION);
  Wire.write((uint8_t)0x00);
  if (Wire.endTransmission() != 0) return -1;
  if (Wire.requestFrom(ADS_DIRECCION, (uint8_t)2) != 2) return -1;
  int16_t cuentas = (int16_t)(((uint16_t)Wire.read() << 8) | (uint16_t)Wire.read());
  if (cuentas < 0) cuentas = 0;                    // un poco bajo 0 V es ruido
  return (int)((cuentas + 4) / 8);
}

void leerPotenciometros(int &brazo, int &antebrazo) {
  brazo = leerSensor(ENTRADA_BRAZO);
  antebrazo = leerSensor(ENTRADA_ANTEBRAZO);
}

int leerAntebrazo() { return leerSensor(ENTRADA_ANTEBRAZO); }
#else
void leerPotenciometros(int &brazo, int &antebrazo) {
  analogRead(A0);                                  // lectura de descarte tras cambiar de canal
  brazo = analogRead(A0);
  analogRead(A1);
  antebrazo = analogRead(A1);
}

int leerAntebrazo() {
  analogRead(A1);
  return analogRead(A1);
}
#endif

bool hayInterrupcion() {
  yield();                                         // ESP8266: deja trabajar al sistema (si no, se reinicia)
  if (Serial.available() > 0) {
    while (Serial.available() > 0) Serial.read();
    soltar();
    Serial.println(F("STOP"));
    return true;
  }
  return false;
}

// ---------------------------------------------------------------- PID del antebrazo
float aGrados(int adc) { return calAng + (adc - calAdc) * calGradosPorCuenta; }

// Con 'quieto' el brazo no se está moviendo: tiene que estar cerca de donde se le pidió.
bool lecturaPosible(int adc, float ref, bool quieto) {
  float medido = aGrados(adc);
  if (adc <= ADC_BORDE || adc >= ADC_MAX - ADC_BORDE) return false;
  if (medido < PID_ANT_MIN - PID_MARGEN || medido > PID_ANT_MAX + PID_MARGEN) return false;
  if (!quieto && fabs(medido - medidoAntes) > PID_SALTO_MAX) return false;
  return fabs(ref - medido) <= (quieto ? PID_LEJOS_QUIETO : PID_LEJOS_MAX);
}

void errorSensor(int adc) {
  Serial.print(F("ERR SENSOR "));
  Serial.println(adc);
}

void pidReiniciar(float medido) {
  integral = 0;
  derivada = 0;
  medidoAntes = medido;
}

// Orden para el servo del antebrazo. La derivada es la de lo medido (cambiada de signo): con la
// referencia quieta es igual a la del error, y no da un golpe cuando la referencia cambia.
float pidOrden(float ref, float medido, float brazo) {
  const float dt = TICK_MS / 1000.0;
  float error = ref - medido;
  integral = constrain(integral + error * dt, -PID_INTEGRAL_MAX, PID_INTEGRAL_MAX);
  derivada += PID_FILTRO_D * ((medidoAntes - medido) / dt - derivada);
  medidoAntes = medido;
  float correccion = kp * error + ki * integral + kd * derivada;
  correccion = constrain(correccion, -PID_CORRECCION_MAX, PID_CORRECCION_MAX);
  float lo = max(PID_ANT_MIN, CODO_MIN - brazo);
  float hi = min(PID_ANT_MAX, CODO_MAX - brazo);
  float orden = ref + correccion;
  return constrain(orden, lo, hi);
}

// El codo se revisa siempre; el antebrazo de 110 a 180, solo con el PID encendido.
bool enLimitesCodo(const float *q) {
  float codo = q[ANTEBRAZO] + q[BRAZO];
  if (pidActivo && (q[ANTEBRAZO] < PID_ANT_MIN || q[ANTEBRAZO] > PID_ANT_MAX)) {
    Serial.print(F("ERR LIMIT 3 "));
    Serial.print(PID_ANT_MIN, 0);
    Serial.print(' ');
    Serial.println(PID_ANT_MAX, 0);
    return false;
  }
  if (codo < CODO_MIN || codo > CODO_MAX) {
    Serial.print(F("ERR LIMIT CODO "));
    Serial.print(CODO_MIN, 0);
    Serial.print(' ');
    Serial.println(CODO_MAX, 0);
    return false;
  }
  return true;
}

bool enLimites(const float *q) {
  for (uint8_t i = 0; i < N; i++) {
    if (q[i] < LIM_MIN[i] || q[i] > LIM_MAX[i]) {
      Serial.print(F("ERR LIMIT "));
      Serial.print(i + 1);
      Serial.print(' ');
      Serial.print(LIM_MIN[i], 0);
      Serial.print(' ');
      Serial.println(LIM_MAX[i], 0);
      return false;
    }
  }
  return enLimitesCodo(q);
}

// Movimiento lento y lineal a q (para referenciar). Devuelve false si se interrumpió.
bool irLento(const float *q) {
  if (!sujetos) sujetar();
  float inicio[N], mayor = 0;
  for (uint8_t i = 0; i < N; i++) {
    inicio[i] = pos[i];
    mayor = max(mayor, fabs(q[i] - pos[i]));
  }
  unsigned long dur = (unsigned long)(mayor / VEL_LENTA * 1000.0) + 1;
  unsigned long t0 = millis(), proximo = t0;
  while (true) {
    if (hayInterrupcion()) return false;
    unsigned long t = millis() - t0;
    float s = t >= dur ? 1.0 : (float)t / dur;
    for (uint8_t i = 0; i < N; i++) escribir(i, inicio[i] + (q[i] - inicio[i]) * s);
    if (s >= 1.0) return true;
    proximo += TICK_MS;
    while ((long)(millis() - proximo) < 0) yield();
  }
}

// Trayectoria quíntica coordinada: misma duración T para las 4 articulaciones.
// Con el PID encendido, lee el antebrazo antes de escribir y corrige su orden.
void trayectoria(unsigned long T, const float *a, const float *b) {
  float mayor = 0;
  for (uint8_t i = 0; i < N; i++) mayor = max(mayor, fabs(b[i] - a[i]));
  if (1.875 * mayor / (T / 1000.0) > VEL_MAX) {
    Serial.println(F("ERR VEL"));
    return;
  }
  if (!irLento(a)) return;
  unsigned long espera = millis();
  while (millis() - espera < 1000) if (hayInterrupcion()) return;

  const unsigned long cola = pidActivo ? PID_COLA_MS : 500;
  bool primero = true;
  Serial.println(F("INICIO"));
  unsigned long t0 = millis(), proximo = t0;
  while (true) {
    unsigned long t = millis() - t0;               // base de tiempo común: servos y ADC
    float s = t >= T ? 1.0 : (float)t / T;
    float f = s * s * s * (10.0 + s * (-15.0 + 6.0 * s));
    float ref[N];
    int adc0, adc1;
    for (uint8_t i = 0; i < N; i++) ref[i] = a[i] + (b[i] - a[i]) * f;
    if (pidActivo) {
      leerPotenciometros(adc0, adc1);
      if (!lecturaPosible(adc1, ref[ANTEBRAZO], primero)) {
        soltar();
        errorSensor(adc1);
        return;
      }
      if (primero) pidReiniciar(aGrados(adc1));
      primero = false;
      float orden = pidOrden(ref[ANTEBRAZO], aGrados(adc1), ref[BRAZO]);
      for (uint8_t i = 0; i < N; i++) escribir(i, i == ANTEBRAZO ? orden : ref[i]);
    } else {
      for (uint8_t i = 0; i < N; i++) escribir(i, ref[i]);
      leerPotenciometros(adc0, adc1);
    }
    Serial.print(F("D,"));
    Serial.print(t);
    for (uint8_t i = 0; i < N; i++) {
      Serial.print(',');
      Serial.print(ref[i], 2);
    }
    Serial.print(',');
    Serial.print(adc0);
    Serial.print(',');
    Serial.print(adc1);
    if (pidActivo) {
      Serial.print(',');
      Serial.print(pos[ANTEBRAZO], 2);             // la orden corregida
    }
    Serial.println();
    if (hayInterrupcion()) return;
    if (t >= T + cola) break;                      // un poco más, para ver el asentamiento
    proximo += TICK_MS;
    while ((long)(millis() - proximo) < 0) yield();
  }
  Serial.println(F("FIN"));
}

void calibracion() {
  while (Serial.available() > 0) Serial.read();
  while (Serial.available() == 0) {
    int brazo, antebrazo;
    leerPotenciometros(brazo, antebrazo);
    Serial.print(F("ADC "));
    Serial.print(brazo);
    Serial.print(' ');
    Serial.println(antebrazo);
    delay(100);
  }
  while (Serial.available() > 0) Serial.read();
  Serial.println(F("OK"));
}

uint8_t leerNumeros(char *p, float *out, uint8_t max) {
  uint8_t n = 0;
  char *tok = strtok(p, " ");
  while (tok != NULL && n < max) {
    out[n++] = atof(tok);
    tok = strtok(NULL, " ");
  }
  return n;
}

// PID OFF  o  PID kp ki kd adc1 ang1 adc2 ang2
void cmdPid(char *p) {
  float v[8];
  if (strcmp(p, "OFF") == 0) {
    pidActivo = false;
    Serial.println(F("OK"));
    return;
  }
  // Solo dígitos, punto y signo: con coma decimal (0,02) atof leería 0 sin avisar.
  if (strspn(p, "0123456789.- ") != strlen(p) || leerNumeros(p, v, 8) != 7) {
    Serial.println(F("ERR ARGS"));
    return;
  }
  bool ok = v[0] >= 0 && v[0] <= KP_MAX && v[1] >= 0 && v[1] <= KI_MAX && v[2] >= 0 && v[2] <= KD_MAX;
  for (uint8_t i = 3; i < 7; i += 2) ok = ok && v[i] >= 0 && v[i] <= ADC_MAX && v[i + 1] >= 0 && v[i + 1] <= 180;
  if (!ok || fabs(v[5] - v[3]) < ADC_CAL_MIN || fabs(v[6] - v[4]) < 20) {
    Serial.println(F("ERR PID"));
    return;
  }
  pidActivo = false;
  calAdc = v[3];
  calAng = v[4];
  calGradosPorCuenta = (v[6] - v[4]) / (v[5] - v[3]);
  int adc = leerAntebrazo();
  if (!lecturaPosible(adc, sujetos ? pos[ANTEBRAZO] : aGrados(adc), true)) {
    errorSensor(adc);
    return;
  }
  kp = v[0];
  ki = v[1];
  kd = v[2];
  pidActivo = true;
  Serial.println(F("OK"));
}

void procesar(char *l) {
  float v[9];
  if (strcmp(l, "PING") == 0) {
    Serial.println(F("PONG"));
  } else if (strcmp(l, "STOP") == 0) {
    soltar();
    Serial.println(F("OK"));
  } else if (strcmp(l, "ENABLE") == 0) {
    sujetar();
    Serial.println(F("OK"));
  } else if (strcmp(l, "CAL") == 0) {
    calibracion();
  } else if (strncmp(l, "MOVE ", 5) == 0) {
    if (leerNumeros(l + 5, v, 4) != 4) { Serial.println(F("ERR ARGS")); return; }
    if (!enLimites(v)) return;
    if (irLento(v)) Serial.println(F("OK"));
  } else if (strncmp(l, "TRAY ", 5) == 0) {
    if (leerNumeros(l + 5, v, 9) != 9) { Serial.println(F("ERR ARGS")); return; }
    unsigned long T = (unsigned long)v[0];
    if (T < T_MIN_MS || T > T_MAX_MS) { Serial.println(F("ERR T")); return; }
    if (!enLimites(v + 1) || !enLimites(v + 5)) return;
    trayectoria(T, v + 1, v + 5);
  } else if (strncmp(l, "PID ", 4) == 0) {
    cmdPid(l + 4);
  } else {
    Serial.println(F("ERR CMD"));
  }
}

void setup() {
  Serial.begin(115200);
#if USAR_PCA9685 || USAR_ADS1115
  Wire.begin();
#endif
#if USAR_PCA9685
  iniciarPca();
#endif
  for (uint8_t i = 0; i < N; i++) pos[i] = HOME[i];
  sujetar();
  Serial.println(F("READY LAB-DINAMICA 1.3"));
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      linea[largo] = '\0';
      if (largo > 0) procesar(linea);
      largo = 0;
    } else if (largo < sizeof(linea) - 1) {
      linea[largo++] = c;
    }
  }
}

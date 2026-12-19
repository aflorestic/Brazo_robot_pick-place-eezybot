/*
  EEZYbotARM MK1 - Firmware de pruebas v0.4

  El Arduino recibe comandos de texto por el puerto serie (115200 baudios,
  una orden por línea) y responde con una línea. La lista completa de
  comandos está en README.md. Resumen:

    PING                          -> PONG
    INFO                          -> OK EEZYBOT-FW 0.4 J=4
    STATUS                        -> POS 90 90 150 0 MOV 0 STOP 0
    MOVE <ART> <grados> [ms]      -> OK
    MOVEALL <b> <br> <ab> <g> [ms]-> OK
    TRACK <b> <br> <ab> <g>       -> OK   (seguimiento suave, ideal para mover en vivo)
    GRIP OPEN|CLOSE [ms]          -> OK
    HOME [ms]                     -> OK
    SPEED <grados/s>              -> OK
    ACCEL <grados/s2>             -> OK   (aceleración del seguimiento)
    LIMITS <ART> [min max [home]] -> OK   (o LIM <ART> min max home)
    LIMITS CODO [min max]         -> OK   (o LIM CODO min max): ANTEBRAZO + BRAZO
    WATCHDOG <ms>                 -> OK   (0 = desactivado)
    STOP                          -> OK STOP   (suelta todos los servos)
    ENABLE                        -> OK        (activa los servos: al encender la placa
                                     arrancan sueltos, y también tras STOP)
    SENSORS                       -> SENS 1027 1662 1618   (mV de los potenciómetros
                                     de BASE, BRAZO y ANTEBRAZO por el ADS1115;
                                     -1 si esa lectura falló. Sigue midiendo
                                     después de STOP: sirve para mover a mano)
    CAL <ART> <mV1> <g1> <mV2> <g2> -> OK   (calibración del sensor: dos puntos, ángulo real en
                                     la escala de los servos; CAL <ART> la consulta)
    PID <ART> <kp> <ki> <kd>      -> OK   (PID externo de BASE, BRAZO o ANTEBRAZO; arranca apagado)
    PID <ART> OFF  ·  PID OFF     -> OK   (apaga una o todas)
    PIDSTAT                       -> PIDS 100 90.0 90.0 150.0 88.2 91.0 NA 91.6 90.0 150.0
                                     (encendidos, referencias, ángulos medidos y órdenes al servo)

  PID externo (desde la versión 0.3): cada 20 ms, para cada articulación con el PID encendido,
      orden = referencia + kp*error + ki*integral + kd*derivada,   error = referencia - medido
  La referencia es la de siempre (MOVE, TRACK, HOME...); el PID solo corrige la orden que recibe el
  servo, que conserva su propio control interno. La corrección no pasa de 15 grados, la orden no sale
  de los límites de la articulación ni del codo. Si el sensor da una lectura imposible, ese paso el servo
  va a la referencia sin corregir; si sigue así 5 pasos seguidos (100 ms), el firmware apaga el PID de esa
  articulación (los servos siguen encendidos y el robot sigue en su referencia) y avisa con
  EVT SENSOR <ART> <mV>. STOP y el watchdog apagan los tres PID.

  Errores: ERR CMD, ERR ARGS, ERR ART, ERR LIMIT <ART o CODO> <min> <max>,
           ERR STOPPED, ERR RANGO, ERR LINEA_LARGA,
           ERR NOSENSOR (sin ADS1115: no está activado o no responde),
           ERR NOCAL (PID sin calibrar el sensor), ERR SENSOR <ART> <mV> (lectura imposible)
  Eventos espontáneos: READY ... (al arrancar), EVT WATCHDOG, EVT SENSOR <ART> <mV>

  Articulaciones: BASE (0), BRAZO (1), ANTEBRAZO (2), GRIPPER (3).

  Placas: Arduino Uno, Nano y Mega, y ESP8266 (NodeMCU, Wemos D1 mini) por
  USB. El mismo archivo sirve para todas.

  Salida a los servos, dos formas (elige con USAR_PCA9685 más abajo):
    - Directa: cada servo a un pin de la placa (librería Servo, ver PINES).
    - Por un módulo PCA9685 (I2C, 16 canales): los servos van a los canales
      del módulo (ver CANALES). Es lo que se usa por defecto con el ESP8266.

  Sensores (USAR_ADS1115): un ADS1115 en el mismo bus I2C lee el voltaje de
  los potenciómetros internos de los servos (ver SENSOR_CANALES). Con el PID
  apagado solo mide; con el PID encendido corrige la orden (ver arriba).
*/

// 1 = servos conectados a un PCA9685 · 0 = servos directo a pines de la placa.
// Por defecto: PCA9685 con el ESP8266, pines directos con el Arduino.
#ifndef USAR_PCA9685
#if defined(ESP8266)
#define USAR_PCA9685 1
#else
#define USAR_PCA9685 0
#endif
#endif

// 1 = leer los potenciómetros con un ADS1115 (I2C, dirección 0x48) · 0 = sin sensores.
// Por defecto va junto con el PCA9685 (el robot con ESP8266 tiene los dos).
#ifndef USAR_ADS1115
#define USAR_ADS1115 USAR_PCA9685
#endif

#if USAR_PCA9685 || USAR_ADS1115
#include <Wire.h>
#endif
#if !USAR_PCA9685
#include <Servo.h>
#endif
#include <ctype.h>
#include <stdlib.h>
#include <string.h>

#define FW_VERSION "0.4"

const long BAUDIOS = 115200;
const uint8_t NUM_ART = 4;
const char *const NOMBRES[NUM_ART] = {"BASE", "BRAZO", "ANTEBRAZO", "GRIPPER"};

#if USAR_PCA9685
// Canal del PCA9685 de cada articulación, en orden BASE, BRAZO, ANTEBRAZO,
// GRIPPER. Si al mover la base se mueve otra articulación, cambia aquí el orden.
const uint8_t CANALES[NUM_ART] = {0, 1, 2, 3};
const uint8_t PCA_DIRECCION = 0x40;   // dirección I2C por defecto del módulo
// I2C del ESP8266: SDA = D2 (GPIO4), SCL = D1 (GPIO5).
// En un Arduino Uno/Nano: SDA = A4, SCL = A5.
#else
// Pines de señal, en orden BASE, BRAZO, ANTEBRAZO, GRIPPER.
// Cámbialos si tu armado es distinto.
#if defined(ESP8266)
// ESP8266 (NodeMCU o Wemos D1 mini). Aquí los números son GPIO, no la
// etiqueta impresa en la placa:
//   base D1 (GPIO5) · brazo D2 (GPIO4) · antebrazo D5 (GPIO14) · gripper D6 (GPIO12)
// No uses D3 (GPIO0), D4 (GPIO2) ni D8 (GPIO15): si un servo los mueve al
// encender, la placa no arranca. Tampoco RX/TX (GPIO3/1), que son el USB.
const uint8_t PINES[NUM_ART] = {5, 4, 14, 12};
#else
// Arduino Uno / Nano / Mega (los mismos del video):
//   base D5 · brazo D3 · antebrazo D4 · gripper D2
const uint8_t PINES[NUM_ART] = {5, 3, 4, 2};
#endif
#endif  // USAR_PCA9685

// Ancho de pulso para 0° y 180° (SG90 / MG90S). Ajusta si tus servos no
// llegan a todo el recorrido o zumban en los extremos.
const int PULSO_MIN_US = 500;
const int PULSO_MAX_US = 2400;

// Límites y posición de reposo por defecto. La app los reemplaza al
// conectarse con los valores de config/calibracion.json.
int limMin[NUM_ART] = {0, 30, 80, 0};
int limMax[NUM_ART] = {180, 140, 180, 60};
int homeDeg[NUM_ART] = {90, 90, 150, 0};

// El codo: el brazo y el antebrazo comparten un mecanismo de barras, y no todas
// sus combinaciones existen. La SUMA ANTEBRAZO + BRAZO tiene que quedar entre
// estos valores; fuera de ellos las piezas chocan entre sí o con la base. Es la
// suma (desde la versión 0.4; antes era la resta) porque en el robot real los
// dos servos del hombro giran en sentidos opuestos: al subir los grados el brazo
// se inclina hacia adelante y el antebrazo sube.
const uint8_t BRAZO = 1;
const uint8_t ANTEBRAZO = 2;
int codoMin = 210;
int codoMax = 327;

#if USAR_ADS1115
// Entrada del ADS1115 (A0 a A3) donde llega el potenciómetro de BASE, BRAZO y
// ANTEBRAZO. La pinza no tiene sensor. En el robot de Alex el brazo llega a A1 y el
// antebrazo a A2: los cables estaban cruzados y Alex los cambió en el ADS1115 el 9 dic 2026
// (su medición de las 23 h ya es con los cables derechos).
const uint8_t NUM_SENSORES = 3;
const uint8_t SENSOR_CANALES[NUM_SENSORES] = {0, 1, 2};
const uint8_t ADS_DIRECCION = 0x48;   // ADDR a GND
#endif

const unsigned long TICK_MS = 20;         // cada cuánto se actualizan los servos (y el PID)
#if USAR_ADS1115
// PID externo de BASE, BRAZO y ANTEBRAZO (los mismos números en eezybot/simulador.py).
const uint8_t NUM_PID = 3;
const float PID_CORRECCION_MAX = 15.0;    // grados: lo más que la orden se aparta de la referencia
const float PID_INTEGRAL_MAX = 5.0;       // grados·s (anti-windup) con Ki = 0
const float PID_INTEGRAL_MAX_G = 8.0;     // grados: lo más que aporta la integral (Ki · integral), sea cual sea Ki
const float PID_FILTRO_D = 0.4;           // 1 = derivada sin filtrar
const int SENSOR_BORDE_MV = 20;           // pegado a 0 o a 4096 mV: cable cortado o en corto
const int SENSOR_MAX_MV = 4096;
const float PID_MARGEN = 20;              // grados fuera de los límites que todavía se aceptan
const float PID_LEJOS = 40;               // grados entre la referencia y lo medido: algo anda mal
const float PID_SALTO = 15;               // grados en 20 ms: el servo no gira tan rápido
const float PID_SALTO_QUIETO = 5;         // lo mismo con la articulación ya llegada: más es un pico del sensor
const uint8_t PID_MALAS_MAX = 5;          // lecturas imposibles seguidas antes de apagar ese PID
const float PID_ZONA = 0.5;               // grados: un error menor no se corrige (zona muerta del servo y pasos del PCA9685)
// Tras un cambio de la referencia el servo ya va hacia ella con su propio control: mientras va en
// camino el PID solo suma lo aprendido (la integral, el error fijo). Con Kp = 1 empujaba de más y el
// brazo se pasaba unos 15° (ensayo del 9 dic). En camino termina cuando el servo para (lo medido
// gira a menos de PID_QUIETO) tras al menos PID_CAMINO_MIN pasos, o a los PID_CAMINO_MAX.
const uint8_t PID_CAMINO_MIN = 3;         // pasos de 20 ms (60 ms)
const uint8_t PID_CAMINO_MAX = 50;        // pasos de 20 ms (1 s)
const float PID_QUIETO = 20.0;            // grados por segundo
const unsigned long PID_ESPERA_MS = 300;  // tras encender los servos: el potenciómetro se asienta
#endif

const unsigned long DURACION_MAX_MS = 60000UL;

struct Movimiento {
  float desde;
  float hacia;
  unsigned long t0;
  unsigned long dur;
  bool activo;
};

#if !USAR_PCA9685
Servo servos[NUM_ART];
#endif
float posActual[NUM_ART];
Movimiento mov[NUM_ART];

// Modo seguimiento (TRACK): cada articulación persigue su objetivo con
// velocidad y aceleración limitadas. Si el objetivo cambia a mitad de camino,
// el movimiento sigue fluido en vez de frenar y arrancar de nuevo.
bool siguiendo[NUM_ART];
float objetivo[NUM_ART];
float vel[NUM_ART];
float aceleracion = 240.0;      // grados/s^2

bool detenido = false;          // true después de STOP o del watchdog
float velocidad = 60.0;         // grados por segundo si no se indica ms
unsigned long watchdogMs = 0;   // 0 = desactivado
unsigned long ultimoCmd = 0;
unsigned long ultimoTick = 0;

#if USAR_ADS1115
// Las lecturas se hacen de a una, sin esperar: se pide una conversión y se
// recoge en una vuelta siguiente del loop, cuando el ADS1115 dice que terminó.
// Cada entrada se renueva cada ~8 ms. sensorMv es la mediana de las SENSOR_MEDIANA
// últimas lecturas: uno o dos picos (ruido del motor) no llegan al PID. Una lectura
// fallida suelta se ignora; recién tras SENSOR_FALLOS_MAX seguidas sensorMv vale -1.
const uint8_t SENSOR_MEDIANA = 5;
const uint8_t SENSOR_FALLOS_MAX = 3;
bool adsPresente = false;
int sensorMv[NUM_SENSORES] = {-1, -1, -1};
int sensorHist[NUM_SENSORES][SENSOR_MEDIANA];
uint8_t sensorHistN[NUM_SENSORES] = {0, 0, 0};
uint8_t sensorFallos[NUM_SENSORES] = {0, 0, 0};
uint8_t sensorTurno = 0;
unsigned long sensorT0 = 0;              // micros() de cuando se pidió la conversión

// Calibración de cada sensor (dos puntos): ángulo = calA + calB * mV.
bool calHecha[NUM_PID] = {false, false, false};
int calPuntos[NUM_PID][4];               // mV1 g1 mV2 g2, para consultarla
float calA[NUM_PID], calB[NUM_PID];
bool pidOn[NUM_PID] = {false, false, false};
float kp[NUM_PID], ki[NUM_PID], kd[NUM_PID];
float integral[NUM_PID], derivada[NUM_PID], medidoAntes[NUM_PID];
bool pidPrimero[NUM_PID];
uint8_t pidMalas[NUM_PID];               // lecturas imposibles seguidas
float refAntes[NUM_PID];                 // la referencia del paso anterior
float correccionAntes[NUM_PID];          // la última corrección (orden - referencia) con una lectura buena
bool pidCamino[NUM_PID];                 // la referencia cambió y el servo todavía va en camino
uint8_t pidCaminoPasos[NUM_PID];
unsigned long pidDesde = 0;              // cuándo se encendieron los servos o el PID
#endif
float ordenServo[NUM_ART];               // lo último que se mandó a cada servo

char linea[64];
uint8_t largo = 0;
bool desbordado = false;

// ---------------------------------------------------------------- prototipos
void escribirServo(uint8_t i, float grados);
void iniciarSalidas();
void salidaMicros(uint8_t i, int us);
void soltarServo(uint8_t i);
void conectarServos();
void pararTodo();
void iniciarMovimiento(uint8_t i, float hacia, unsigned long dur);
unsigned long duracionPara(uint8_t i, float hacia);
void actualizarMovimientos(unsigned long ahora, float dt);
void pasoSeguimiento(uint8_t i, float dt);
bool hayMovimiento();
void leerSerie();
void procesar(char *cmd);
bool leerEntero(const char *s, long &out);
int leerArticulacion(const char *s);
bool leerDuracion(const char *s, long &out);
void errorLimite(uint8_t i);
int redondear(float g);
float destinoDe(uint8_t i);
bool codoPermite(float brazo, float antebrazo);
bool codoPermiteMover(uint8_t i, float grados);
void frenarEnCodo(uint8_t i, float antes);
void errorCodo();
void cmdLimitesCodo();
void cmdStatus();
void cmdMove();
void cmdMoveAll();
void cmdGrip();
void cmdHome();
void cmdSpeed();
void cmdTrack();
void cmdAccel();
void cmdLimits();
void cmdWatchdog();
void cmdSensors();
void cmdCal();
void cmdPid();
void cmdPidStat();
void iniciarSensores();
void leerSensores(unsigned long ahora);
bool pidManda(uint8_t i);
void pasoPid();
void apagarPid();

// ---------------------------------------------------------------- arranque
void setup() {
  Serial.begin(BAUDIOS);
  for (uint8_t i = 0; i < NUM_ART; i++) {
    posActual[i] = homeDeg[i];
    ordenServo[i] = homeDeg[i];
    mov[i].activo = false;
    siguiendo[i] = false;
    vel[i] = 0;
  }
#if USAR_PCA9685 || USAR_ADS1115
  Wire.begin();                       // ESP8266: SDA D2, SCL D1 · Uno/Nano: SDA A4, SCL A5
#endif
  iniciarSalidas();
  // Arranca con los servos sueltos (STATUS dice STOP 1): nada se mueve hasta que llegue ENABLE.
  // Al recibirlo, cada servo va a su HOME: dejar el brazo cerca de esa pose antes de reactivar.
  detenido = true;
  iniciarSensores();
  ultimoCmd = millis();
  // El ESP8266 escribe al arrancar unos bytes a otra velocidad: el salto de línea los deja
  // en una línea aparte para que la PC reconozca el READY.
  Serial.println();
  Serial.println(F("READY EEZYBOT-FW " FW_VERSION));
}

void loop() {
  leerSerie();
  unsigned long ahora = millis();
  leerSensores(ahora);
  if (ahora - ultimoTick >= TICK_MS) {
    float dt = (ahora - ultimoTick) / 1000.0;
    if (dt > 0.1) dt = 0.1;
    ultimoTick = ahora;
    actualizarMovimientos(ahora, dt);
    pasoPid();
  }
  if (watchdogMs > 0 && !detenido && (ahora - ultimoCmd) > watchdogMs) {
    pararTodo();
    Serial.println(F("EVT WATCHDOG"));
  }
}

// ---------------------------------------------------------------- servos
#if USAR_PCA9685
// Registros del PCA9685 (hoja de datos NXP).
const uint8_t PCA_MODE1 = 0x00;
const uint8_t PCA_MODE2 = 0x01;
const uint8_t PCA_LED0 = 0x06;        // 4 registros por canal: ON_L ON_H OFF_L OFF_H
const uint8_t PCA_PRESCALE = 0xFE;
// Oscilador interno de 25 MHz: prescale = 25e6 / (4096 * 50 Hz) - 1 = 121.
const uint8_t PCA_PRESCALE_50HZ = 121;
const long PCA_PERIODO_US = 20000;    // 50 Hz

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

void iniciarSalidas() {
  pcaEscribir(PCA_MODE1, 0x10);       // dormir para poder cambiar la frecuencia
  pcaEscribir(PCA_PRESCALE, PCA_PRESCALE_50HZ);
  pcaEscribir(PCA_MODE2, 0x04);       // salidas totem-pole (lo normal para servos)
  pcaEscribir(PCA_MODE1, 0x20);       // despertar, auto-incremento de registro
  delay(1);
  pcaEscribir(PCA_MODE1, 0xA0);       // reiniciar el PWM
  for (uint8_t i = 0; i < NUM_ART; i++) soltarServo(i);
}

void salidaMicros(uint8_t i, int us) {
  uint16_t cuentas = (uint16_t)(((long)us * 4096L + PCA_PERIODO_US / 2) / PCA_PERIODO_US);
  pcaCanal(CANALES[i], 0, cuentas);
}

void soltarServo(uint8_t i) {
  pcaCanal(CANALES[i], 0, 0x1000);    // bit "siempre apagado": sin pulso, el servo queda suelto
}

void conectarServos() {
  for (uint8_t i = 0; i < NUM_ART; i++) escribirServo(i, posActual[i]);
}
#else
void iniciarSalidas() {}

void salidaMicros(uint8_t i, int us) {
  servos[i].writeMicroseconds(us);
}

void soltarServo(uint8_t i) {
  servos[i].detach();
}

void conectarServos() {
  for (uint8_t i = 0; i < NUM_ART; i++) {
    servos[i].attach(PINES[i], PULSO_MIN_US, PULSO_MAX_US);
    escribirServo(i, posActual[i]);
  }
}
#endif

// ---------------------------------------------------------------- sensores
#if USAR_ADS1115
// Registros del ADS1115 (hoja de datos TI): 0 = conversión, 1 = configuración.
// Configuración para una lectura suelta: OS=1 (empezar), MUX=1xx (entrada contra
// GND), PGA=001 (±4,096 V: 0,125 mV por cuenta), MODE=1 (una vez), DR=111
// (860 lecturas por segundo, ~1,2 ms) y comparador apagado (11).
const uint8_t ADS_CONVERSION = 0x00;
const uint8_t ADS_CONFIG = 0x01;
const unsigned long ADS_ESPERA_US = 1300;     // una conversión a 860/s dura ~1,2 ms (±10 %)
const unsigned long ADS_PLAZO_US = 10000;     // si no termina en 10 ms, esa lectura falló

void adsPedir(uint8_t canal) {
  uint16_t config = 0x8000 | ((uint16_t)(4 + canal) << 12) | 0x0200 | 0x0100 | 0x00E0 | 0x0003;
  Wire.beginTransmission(ADS_DIRECCION);
  Wire.write(ADS_CONFIG);
  Wire.write((uint8_t)(config >> 8));
  Wire.write((uint8_t)(config & 0xFF));
  Wire.endTransmission();
}

// 1 = terminó la conversión del canal pedido (bit OS del registro de configuración),
// 0 = todavía convierte (o no contestó), -1 = el ADS1115 tiene otro canal: no recibió el pedido.
// Si se lee antes de que termine, o sin que haya recibido el pedido, el registro de
// conversión tiene la lectura del canal anterior: así el antebrazo llegaba a leer el
// voltaje del brazo (visto el 10 dic 2026).
int8_t adsEstado(uint8_t canal) {
  Wire.beginTransmission(ADS_DIRECCION);
  Wire.write(ADS_CONFIG);
  if (Wire.endTransmission() != 0) return 0;
  if (Wire.requestFrom(ADS_DIRECCION, (uint8_t)2) != 2) return 0;
  uint8_t alto = (uint8_t)Wire.read();
  Wire.read();
  if (((alto >> 4) & 0x07) != 4 + canal) return -1;
  return (alto & 0x80) ? 1 : 0;
}

// Guarda una lectura (-1 si falló) y deja en sensorMv la mediana de las últimas.
void guardarLectura(uint8_t s, int mv) {
  if (mv < 0) {
    if (++sensorFallos[s] >= SENSOR_FALLOS_MAX) {
      sensorFallos[s] = SENSOR_FALLOS_MAX;
      sensorHistN[s] = 0;
      sensorMv[s] = -1;
    }
    return;
  }
  sensorFallos[s] = 0;
  int *h = sensorHist[s];
  for (uint8_t k = 0; k + 1 < SENSOR_MEDIANA; k++) h[k] = h[k + 1];
  h[SENSOR_MEDIANA - 1] = mv;
  if (sensorHistN[s] < SENSOR_MEDIANA) sensorHistN[s]++;
  uint8_t n = sensorHistN[s];
  int orden[SENSOR_MEDIANA];
  for (uint8_t k = 0; k < n; k++) {             // las n últimas, ordenadas por inserción
    int v = h[SENSOR_MEDIANA - n + k];
    int j = k;
    while (j > 0 && orden[j - 1] > v) { orden[j] = orden[j - 1]; j--; }
    orden[j] = v;
  }
  sensorMv[s] = orden[n / 2];
}

// Lee la última conversión en mV, o -1 si el ADS1115 no contestó.
int adsLeerMv() {
  Wire.beginTransmission(ADS_DIRECCION);
  Wire.write(ADS_CONVERSION);
  if (Wire.endTransmission() != 0) return -1;
  if (Wire.requestFrom(ADS_DIRECCION, (uint8_t)2) != 2) return -1;
  uint16_t alto = (uint16_t)Wire.read();       // primero el byte alto (dos read() en una misma
  uint16_t bajo = (uint16_t)Wire.read();       // expresión no tienen un orden garantizado)
  int16_t cuentas = (int16_t)((alto << 8) | bajo);
  if (cuentas < 0) cuentas = 0;       // un poco bajo 0 V es ruido
  return (int)((cuentas + 4) / 8);    // 0,125 mV por cuenta, redondeado
}

void iniciarSensores() {
  Wire.beginTransmission(ADS_DIRECCION);
  adsPresente = Wire.endTransmission() == 0;
  if (!adsPresente) return;
  sensorTurno = 0;
  adsPedir(SENSOR_CANALES[0]);
  sensorT0 = micros();
}

void leerSensores(unsigned long) {
  if (!adsPresente) return;
  unsigned long pasado = micros() - sensorT0;
  if (pasado < ADS_ESPERA_US) return;
  int8_t estado = adsEstado(SENSOR_CANALES[sensorTurno]);
  if (estado < 0 && pasado < ADS_PLAZO_US) {   // el pedido se perdió en el bus: pedirlo otra vez
    adsPedir(SENSOR_CANALES[sensorTurno]);
    return;
  }
  if (estado > 0) guardarLectura(sensorTurno, adsLeerMv());
  else if (pasado < ADS_PLAZO_US) return;      // todavía convirtiendo: se recoge en otra vuelta
  else guardarLectura(sensorTurno, -1);
  sensorTurno = (uint8_t)((sensorTurno + 1) % NUM_SENSORES);
  adsPedir(SENSOR_CANALES[sensorTurno]);
  sensorT0 = micros();
}
#else
void iniciarSensores() {}
void leerSensores(unsigned long) {}
#endif

void escribirServo(uint8_t i, float grados) {
  ordenServo[i] = grados;
  long us = PULSO_MIN_US + (long)((grados / 180.0) * (PULSO_MAX_US - PULSO_MIN_US) + 0.5);
  salidaMicros(i, (int)us);
}

void pararTodo() {
  apagarPid();
  for (uint8_t i = 0; i < NUM_ART; i++) {
    mov[i].activo = false;
    siguiendo[i] = false;
    vel[i] = 0;
    soltarServo(i);
  }
  detenido = true;
}

unsigned long duracionPara(uint8_t i, float hacia) {
  float delta = hacia - posActual[i];
  if (delta < 0) delta = -delta;
  return (unsigned long)(delta / velocidad * 1000.0 + 0.5);
}

void iniciarMovimiento(uint8_t i, float hacia, unsigned long dur) {
  siguiendo[i] = false;
  vel[i] = 0;
  if (dur == 0 || hacia == posActual[i]) {
    posActual[i] = hacia;
    mov[i].activo = false;
    if (!pidManda(i)) escribirServo(i, hacia);
    return;
  }
  mov[i].desde = posActual[i];
  mov[i].hacia = hacia;
  mov[i].t0 = millis();
  mov[i].dur = dur;
  mov[i].activo = true;
}

// Seguimiento: acelera hasta la velocidad máxima y frena justo a tiempo
// para llegar al objetivo sin pasarse (perfil trapezoidal).
void pasoSeguimiento(uint8_t i, float dt) {
  float d = objetivo[i] - posActual[i];
  float distancia = d < 0 ? -d : d;
  float rapidez = vel[i] < 0 ? -vel[i] : vel[i];
  if (distancia < 0.05 && rapidez < 2.0) {
    posActual[i] = objetivo[i];
    vel[i] = 0;
    siguiendo[i] = false;
    return;
  }
  float vFrenado = sqrt(2.0 * aceleracion * distancia);
  float vDeseada = vFrenado < velocidad ? vFrenado : velocidad;
  if (d < 0) vDeseada = -vDeseada;
  float cambio = vDeseada - vel[i];
  float maxCambio = aceleracion * dt;
  if (cambio > maxCambio) cambio = maxCambio;
  if (cambio < -maxCambio) cambio = -maxCambio;
  vel[i] += cambio;
  posActual[i] += vel[i] * dt;
  float resto = objetivo[i] - posActual[i];
  if ((d > 0 && resto <= 0) || (d < 0 && resto >= 0)) {  // llegó o se pasó: queda justo en el objetivo
    posActual[i] = objetivo[i];
    vel[i] = 0;
    siguiendo[i] = false;
  }
}

// ---------------------------------------------------------------- codo
int redondear(float g) { return (int)(g + 0.5); }

// A dónde va una articulación: si está quieta, donde está.
float destinoDe(uint8_t i) {
  if (mov[i].activo) return mov[i].hacia;
  return siguiendo[i] ? objetivo[i] : posActual[i];
}

// Si el brazo ya está fuera del rango (por ejemplo, tras probar un ángulo en la
// calibración), se acepta quedarse igual o mejorar, nunca empeorar.
bool codoPermite(float brazo, float antebrazo) {
  float d = antebrazo + brazo;
  int hoy = redondear(posActual[ANTEBRAZO]) + redondear(posActual[BRAZO]);
  if (d < codoMin) return d >= hoy;
  if (d > codoMax) return d <= hoy;
  return true;
}

// Una sola articulación: la otra puede estar moviéndose, así que se revisa con
// la posición que tiene ahora y con la que va a tener.
bool codoPermiteMover(uint8_t i, float grados) {
  if (i == BRAZO) return codoPermite(grados, posActual[ANTEBRAZO]) && codoPermite(grados, destinoDe(ANTEBRAZO));
  if (i == ANTEBRAZO) return codoPermite(posActual[BRAZO], grados) && codoPermite(destinoDe(BRAZO), grados);
  return true;
}

// En el seguimiento cada articulación avanza a su ritmo: la que llegaría primero
// al tope del codo acompaña a la otra hasta que haya lugar.
void frenarEnCodo(uint8_t i, float antes) {
  uint8_t otra = i == BRAZO ? ANTEBRAZO : BRAZO;
  float d = posActual[ANTEBRAZO] + posActual[BRAZO];
  float dAntes = antes + posActual[otra];
  float tope;
  bool cerrando = d < codoMin && d < dAntes;
  if (cerrando) tope = dAntes < codoMin ? dAntes : codoMin;
  else if (d > codoMax && d > dAntes) tope = dAntes > codoMax ? dAntes : codoMax;
  else return;
  posActual[i] = tope - posActual[otra];
  float falta = destinoDe(otra) - posActual[otra];
  // Cerrando (la suma quedó corta), hace lugar que la otra suba; abriendo, que baje.
  siguiendo[i] = cerrando ? falta > 0 : falta < 0;
  vel[i] = siguiendo[i] ? vel[otra] : 0;
}

// Interpolación con aceleración y frenado suaves (curva "smoothstep").
void actualizarMovimientos(unsigned long ahora, float dt) {
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (siguiendo[i]) {
      float antes = posActual[i];
      pasoSeguimiento(i, dt);
      if (i == BRAZO || i == ANTEBRAZO) frenarEnCodo(i, antes);
      if (!pidManda(i)) escribirServo(i, posActual[i]);
      continue;
    }
    if (!mov[i].activo) continue;
    unsigned long t = ahora - mov[i].t0;
    if (t >= mov[i].dur) {
      posActual[i] = mov[i].hacia;
      mov[i].activo = false;
    } else {
      float s = (float)t / (float)mov[i].dur;
      s = s * s * (3.0 - 2.0 * s);
      posActual[i] = mov[i].desde + (mov[i].hacia - mov[i].desde) * s;
    }
    if (!pidManda(i)) escribirServo(i, posActual[i]);
  }
}

bool hayMovimiento() {
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (mov[i].activo || siguiendo[i]) return true;
  }
  return false;
}

// ---------------------------------------------------------------- serie
void leerSerie() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      linea[largo] = '\0';
      if (desbordado) {
        Serial.println(F("ERR LINEA_LARGA"));
      } else if (largo > 0) {
        procesar(linea);
      }
      largo = 0;
      desbordado = false;
    } else if (largo < sizeof(linea) - 1) {
      linea[largo++] = (char)toupper(c);
    } else {
      desbordado = true;
    }
  }
}

bool leerEntero(const char *s, long &out) {
  if (s == NULL || *s == '\0') return false;
  char *fin;
  out = strtol(s, &fin, 10);
  return *fin == '\0';
}

int leerArticulacion(const char *s) {
  if (s == NULL) return -1;
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (strcmp(s, NOMBRES[i]) == 0) return i;
  }
  long n;
  if (leerEntero(s, n) && n >= 0 && n < NUM_ART) return (int)n;
  return -1;
}

// Duración opcional en ms. Devuelve false si viene pero no es válida.
bool leerDuracion(const char *s, long &out) {
  out = -1;
  if (s == NULL) return true;
  return leerEntero(s, out) && out >= 0 && (unsigned long)out <= DURACION_MAX_MS;
}

void errorLimite(uint8_t i) {
  Serial.print(F("ERR LIMIT "));
  Serial.print(NOMBRES[i]);
  Serial.print(' ');
  Serial.print(limMin[i]);
  Serial.print(' ');
  Serial.println(limMax[i]);
}

void errorCodo() {
  Serial.print(F("ERR LIMIT CODO "));
  Serial.print(codoMin);
  Serial.print(' ');
  Serial.println(codoMax);
}

void procesar(char *cmd) {
  ultimoCmd = millis();
  char *nombre = strtok(cmd, " ");
  if (nombre == NULL) return;

  if (strcmp(nombre, "PING") == 0) {
    Serial.println(F("PONG"));
  } else if (strcmp(nombre, "INFO") == 0) {
    Serial.print(F("OK EEZYBOT-FW " FW_VERSION " J="));
    Serial.println(NUM_ART);
  } else if (strcmp(nombre, "STATUS") == 0) {
    cmdStatus();
  } else if (strcmp(nombre, "STOP") == 0) {
    pararTodo();
    Serial.println(F("OK STOP"));
  } else if (strcmp(nombre, "ENABLE") == 0) {
    if (detenido) {
      conectarServos();
      detenido = false;
#if USAR_ADS1115
      pidDesde = millis();
#endif
    }
    Serial.println(F("OK"));
  } else if (strcmp(nombre, "MOVE") == 0) {
    cmdMove();
  } else if (strcmp(nombre, "MOVEALL") == 0) {
    cmdMoveAll();
  } else if (strcmp(nombre, "GRIP") == 0) {
    cmdGrip();
  } else if (strcmp(nombre, "HOME") == 0) {
    cmdHome();
  } else if (strcmp(nombre, "SPEED") == 0) {
    cmdSpeed();
  } else if (strcmp(nombre, "TRACK") == 0) {
    cmdTrack();
  } else if (strcmp(nombre, "ACCEL") == 0) {
    cmdAccel();
  } else if (strcmp(nombre, "LIMITS") == 0) {
    cmdLimits();
  } else if (strcmp(nombre, "WATCHDOG") == 0) {
    cmdWatchdog();
  } else if (strcmp(nombre, "SENSORS") == 0) {
    cmdSensors();
  } else if (strcmp(nombre, "CAL") == 0) {
    cmdCal();
  } else if (strcmp(nombre, "PID") == 0) {
    cmdPid();
  } else if (strcmp(nombre, "PIDSTAT") == 0) {
    cmdPidStat();
  } else {
    Serial.println(F("ERR CMD"));
  }
}

// ---------------------------------------------------------------- comandos
void cmdStatus() {
  Serial.print(F("POS"));
  for (uint8_t i = 0; i < NUM_ART; i++) {
    Serial.print(' ');
    Serial.print((int)(posActual[i] + 0.5));
  }
  Serial.print(F(" MOV "));
  Serial.print(hayMovimiento() ? 1 : 0);
  Serial.print(F(" STOP "));
  Serial.println(detenido ? 1 : 0);
}

void cmdMove() {
  int i = leerArticulacion(strtok(NULL, " "));
  if (i < 0) { Serial.println(F("ERR ART")); return; }
  long grados, ms;
  if (!leerEntero(strtok(NULL, " "), grados) || !leerDuracion(strtok(NULL, " "), ms)) {
    Serial.println(F("ERR ARGS"));
    return;
  }
  if (detenido) { Serial.println(F("ERR STOPPED")); return; }
  if (grados < limMin[i] || grados > limMax[i]) { errorLimite(i); return; }
  if (!codoPermiteMover(i, grados)) { errorCodo(); return; }
  iniciarMovimiento(i, grados, ms >= 0 ? (unsigned long)ms : duracionPara(i, grados));
  Serial.println(F("OK"));
}

void cmdMoveAll() {
  long grados[NUM_ART];
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (!leerEntero(strtok(NULL, " "), grados[i])) { Serial.println(F("ERR ARGS")); return; }
  }
  long ms;
  if (!leerDuracion(strtok(NULL, " "), ms)) { Serial.println(F("ERR ARGS")); return; }
  if (detenido) { Serial.println(F("ERR STOPPED")); return; }
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (grados[i] < limMin[i] || grados[i] > limMax[i]) { errorLimite(i); return; }
  }
  if (!codoPermite(grados[BRAZO], grados[ANTEBRAZO])) { errorCodo(); return; }
  // Sin ms, todas las articulaciones terminan juntas a la velocidad configurada.
  unsigned long dur = 0;
  if (ms >= 0) {
    dur = (unsigned long)ms;
  } else {
    for (uint8_t i = 0; i < NUM_ART; i++) {
      unsigned long d = duracionPara(i, grados[i]);
      if (d > dur) dur = d;
    }
  }
  for (uint8_t i = 0; i < NUM_ART; i++) iniciarMovimiento(i, grados[i], dur);
  Serial.println(F("OK"));
}

void cmdGrip() {
  char *modo = strtok(NULL, " ");
  long ms;
  if (modo == NULL || !leerDuracion(strtok(NULL, " "), ms)) { Serial.println(F("ERR ARGS")); return; }
  int destino;
  if (strcmp(modo, "OPEN") == 0) destino = limMax[3];
  else if (strcmp(modo, "CLOSE") == 0) destino = limMin[3];
  else { Serial.println(F("ERR ARGS")); return; }
  if (detenido) { Serial.println(F("ERR STOPPED")); return; }
  iniciarMovimiento(3, destino, ms >= 0 ? (unsigned long)ms : duracionPara(3, destino));
  Serial.println(F("OK"));
}

void cmdHome() {
  long ms;
  if (!leerDuracion(strtok(NULL, " "), ms)) { Serial.println(F("ERR ARGS")); return; }
  if (detenido) { Serial.println(F("ERR STOPPED")); return; }
  if (!codoPermite(homeDeg[BRAZO], homeDeg[ANTEBRAZO])) { errorCodo(); return; }
  unsigned long dur = 0;
  if (ms >= 0) {
    dur = (unsigned long)ms;
  } else {
    for (uint8_t i = 0; i < NUM_ART; i++) {
      unsigned long d = duracionPara(i, homeDeg[i]);
      if (d > dur) dur = d;
    }
  }
  for (uint8_t i = 0; i < NUM_ART; i++) iniciarMovimiento(i, homeDeg[i], dur);
  Serial.println(F("OK"));
}

void cmdSpeed() {
  long v;
  if (!leerEntero(strtok(NULL, " "), v)) { Serial.println(F("ERR ARGS")); return; }
  if (v < 1 || v > 360) { Serial.println(F("ERR RANGO")); return; }
  velocidad = (float)v;
  Serial.println(F("OK"));
}

void cmdTrack() {
  long grados[NUM_ART];
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (!leerEntero(strtok(NULL, " "), grados[i])) { Serial.println(F("ERR ARGS")); return; }
  }
  if (strtok(NULL, " ") != NULL) { Serial.println(F("ERR ARGS")); return; }
  if (detenido) { Serial.println(F("ERR STOPPED")); return; }
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (grados[i] < limMin[i] || grados[i] > limMax[i]) { errorLimite(i); return; }
  }
  if (!codoPermite(grados[BRAZO], grados[ANTEBRAZO])) { errorCodo(); return; }
  for (uint8_t i = 0; i < NUM_ART; i++) {
    if (mov[i].activo) {  // venía en un movimiento con tiempo: sigue desde donde está
      mov[i].activo = false;
      vel[i] = 0;
    }
    objetivo[i] = grados[i];
    if (objetivo[i] != posActual[i] || vel[i] != 0) siguiendo[i] = true;
  }
  Serial.println(F("OK"));
}

void cmdAccel() {
  long a;
  if (!leerEntero(strtok(NULL, " "), a)) { Serial.println(F("ERR ARGS")); return; }
  if (a < 10 || a > 5000) { Serial.println(F("ERR RANGO")); return; }
  aceleracion = (float)a;
  Serial.println(F("OK"));
}

// LIMITS CODO [min max]: la suma ANTEBRAZO + BRAZO.
void cmdLimitesCodo() {
  char *a = strtok(NULL, " ");
  if (a == NULL) {  // solo consulta
    Serial.print(F("LIM CODO "));
    Serial.print(codoMin);
    Serial.print(' ');
    Serial.println(codoMax);
    return;
  }
  long mn, mx;
  if (!leerEntero(a, mn) || !leerEntero(strtok(NULL, " "), mx)) { Serial.println(F("ERR ARGS")); return; }
  if (mn < 0 || mx > 360 || mn >= mx) { Serial.println(F("ERR RANGO")); return; }
  codoMin = (int)mn;
  codoMax = (int)mx;
  Serial.println(F("OK"));
}

void cmdLimits() {
  char *cual = strtok(NULL, " ");
  if (cual != NULL && strcmp(cual, "CODO") == 0) { cmdLimitesCodo(); return; }
  int i = leerArticulacion(cual);
  if (i < 0) { Serial.println(F("ERR ART")); return; }
  char *a = strtok(NULL, " ");
  if (a == NULL) {  // solo consulta
    Serial.print(F("LIM "));
    Serial.print(NOMBRES[i]);
    Serial.print(' ');
    Serial.print(limMin[i]);
    Serial.print(' ');
    Serial.print(limMax[i]);
    Serial.print(' ');
    Serial.println(homeDeg[i]);
    return;
  }
  long mn, mx, hm;
  if (!leerEntero(a, mn) || !leerEntero(strtok(NULL, " "), mx)) { Serial.println(F("ERR ARGS")); return; }
  char *h = strtok(NULL, " ");
  if (h == NULL) {
    hm = homeDeg[i];
    if (hm < mn) hm = mn;
    if (hm > mx) hm = mx;
  } else if (!leerEntero(h, hm)) {
    Serial.println(F("ERR ARGS"));
    return;
  }
  if (mn < 0 || mx > 180 || mn >= mx || hm < mn || hm > mx) { Serial.println(F("ERR RANGO")); return; }
  limMin[i] = (int)mn;
  limMax[i] = (int)mx;
  homeDeg[i] = (int)hm;
  Serial.println(F("OK"));
}

void cmdWatchdog() {
  long ms;
  if (!leerEntero(strtok(NULL, " "), ms)) { Serial.println(F("ERR ARGS")); return; }
  if (ms != 0 && (ms < 100 || ms > 60000)) { Serial.println(F("ERR RANGO")); return; }
  watchdogMs = (unsigned long)ms;
  ultimoCmd = millis();
  Serial.println(F("OK"));
}

void cmdSensors() {
#if USAR_ADS1115
  if (adsPresente) {
    Serial.print(F("SENS"));
    for (uint8_t i = 0; i < NUM_SENSORES; i++) {
      Serial.print(' ');
      Serial.print(sensorMv[i]);
    }
    Serial.println("");
    return;
  }
#endif
  Serial.println(F("ERR NOSENSOR"));
}

// ---------------------------------------------------------------- PID externo
#if USAR_ADS1115
// La articulación con PID que ya terminó de esperar: su servo lo escribe pasoPid().
bool pidManda(uint8_t i) {
  return i < NUM_PID && pidOn[i] && !detenido && millis() - pidDesde >= PID_ESPERA_MS;
}

float aGrados(uint8_t i, int mv) { return calA[i] + calB[i] * mv; }

bool refCambio(uint8_t i, float ref) { return fabs(ref - refAntes[i]) > 0.001; }

// Una lectura que no puede ser real: sin respuesta, pegada a un extremo, fuera del
// recorrido, muy lejos de la referencia (salvo en camino: tras un escalón grande es
// normal) o un salto que el servo no puede dar (más permitido tras pasos descartados,
// porque lo medido antes es más viejo).
bool lecturaPosible(uint8_t i, float ref) {
  int mv = sensorMv[i];
  if (mv < SENSOR_BORDE_MV || mv > SENSOR_MAX_MV - SENSOR_BORDE_MV) return false;
  float medido = aGrados(i, mv);
  if (medido < limMin[i] - PID_MARGEN || medido > limMax[i] + PID_MARGEN) return false;
  bool camino = pidCamino[i] || refCambio(i, ref);
  if (!camino && fabs(ref - medido) > PID_LEJOS) return false;
  float salto = camino ? PID_SALTO : PID_SALTO_QUIETO;
  if (!pidPrimero[i] && fabs(medido - medidoAntes[i]) > salto * (pidMalas[i] + 1)) return false;
  return true;
}

void apagarPid() {
  for (uint8_t i = 0; i < NUM_PID; i++) pidOn[i] = false;
}

// EVT SENSOR (se apagó el PID de esa articulación) o ERR SENSOR (no se pudo encender).
void avisarSensor(uint8_t i, bool evento) {
  Serial.print(evento ? F("EVT SENSOR ") : F("ERR SENSOR "));
  Serial.print(NOMBRES[i]);
  Serial.print(' ');
  Serial.println(sensorMv[i]);
}

// La orden corregida de una articulación. La derivada es la de lo medido (cambiada de
// signo): con la referencia quieta es igual a la del error, y no da un golpe cuando la
// referencia cambia. saltados: pasos descartados justo antes (lo medido antes es más viejo).
float ordenLimitada(uint8_t i, float ref, float orden);

float ordenPid(uint8_t i, float ref, float medido, uint8_t saltados) {
  const float dt = TICK_MS / 1000.0;
  if (pidPrimero[i]) {
    pidPrimero[i] = false;
    integral[i] = 0;
    derivada[i] = 0;
    medidoAntes[i] = medido;
    refAntes[i] = ref;
    pidCamino[i] = false;
    correccionAntes[i] = 0;
  }
  derivada[i] += PID_FILTRO_D * ((medidoAntes[i] - medido) / (dt * (saltados + 1)) - derivada[i]);
  medidoAntes[i] = medido;
  if (refCambio(i, ref)) { pidCamino[i] = true; pidCaminoPasos[i] = 0; }
  refAntes[i] = ref;
  if (pidCamino[i]) {
    if (pidCaminoPasos[i] < 255) pidCaminoPasos[i]++;
    if (pidCaminoPasos[i] >= PID_CAMINO_MAX || (pidCaminoPasos[i] >= PID_CAMINO_MIN && fabs(derivada[i]) < PID_QUIETO))
      pidCamino[i] = false;
  }
  float error = 0;
  float integralAntes = integral[i];
  float correccion = ki[i] * integral[i];       // en camino, solo lo aprendido
  if (!pidCamino[i]) {
    error = ref - medido;
    if (fabs(error) < PID_ZONA) error = 0;
    float limite = ki[i] > 0 ? PID_INTEGRAL_MAX_G / ki[i] : PID_INTEGRAL_MAX;
    integral[i] = constrain(integral[i] + error * dt, -limite, limite);
    correccion = kp[i] * error + ki[i] * integral[i] + kd[i] * derivada[i];
  }
  float sinRecorte = ref + correccion;
  float orden = ordenLimitada(i, ref, ref + correccion);
  // Anti-windup: si la orden quedó recortada, la integral no sigue creciendo hacia ese lado.
  if (orden != sinRecorte && (sinRecorte - orden) * error > 0) integral[i] = integralAntes;
  correccionAntes[i] = orden - ref;
  return orden;
}

// La orden dentro de la corrección máxima, los límites y el codo (contra lo último que
// recibió la otra articulación). La referencia siempre vale.
float ordenLimitada(uint8_t i, float ref, float orden) {
  orden = constrain(orden, ref - PID_CORRECCION_MAX, ref + PID_CORRECCION_MAX);
  float lo = limMin[i], hi = limMax[i];
  if (i == BRAZO) { lo = max(lo, codoMin - ordenServo[ANTEBRAZO]); hi = min(hi, codoMax - ordenServo[ANTEBRAZO]); }
  if (i == ANTEBRAZO) { lo = max(lo, codoMin - ordenServo[BRAZO]); hi = min(hi, codoMax - ordenServo[BRAZO]); }
  if (lo > ref) lo = ref;
  if (hi < ref) hi = ref;
  return constrain(orden, lo, hi);
}

void pasoPid() {
  for (uint8_t i = 0; i < NUM_PID; i++) {
    if (!pidManda(i)) continue;
    if (!lecturaPosible(i, posActual[i])) {
      // Sin lectura buena se mantiene la última corrección (si la orden cayera a la
      // referencia, el brazo daría un golpe de lo que corregía).
      escribirServo(i, pidPrimero[i] ? posActual[i] : ordenLimitada(i, posActual[i], posActual[i] + correccionAntes[i]));
      if (++pidMalas[i] >= PID_MALAS_MAX) {    // sin PID: el servo va a la referencia, como siempre
        escribirServo(i, posActual[i]);
        pidOn[i] = false;
        avisarSensor(i, true);
      }
      continue;
    }
    uint8_t saltados = pidMalas[i];
    pidMalas[i] = 0;
    escribirServo(i, ordenPid(i, posActual[i], aGrados(i, sensorMv[i]), saltados));
  }
  // El BRAZO se corrigió contra la orden vieja del ANTEBRAZO: si la del ANTEBRAZO cambió
  // después, la suma puede haber quedado fuera del codo. Se arregla moviendo el BRAZO hacia
  // su referencia (sin pasarla).
  if (pidManda(BRAZO)) {
    float suma = ordenServo[BRAZO] + ordenServo[ANTEBRAZO];
    float exceso = suma < codoMin ? suma - codoMin : (suma > codoMax ? suma - codoMax : 0);
    if (exceso != 0) {
      float b = ordenServo[BRAZO] - exceso;
      if ((b - posActual[BRAZO]) * (ordenServo[BRAZO] - posActual[BRAZO]) < 0) b = posActual[BRAZO];
      escribirServo(BRAZO, b);
    }
  }
}

bool leerDecimal(const char *s, float &out) {
  if (s == NULL || *s == '\0') return false;
  char *fin;
  out = (float)strtod(s, &fin);
  return *fin == '\0';
}

// Solo BASE, BRAZO y ANTEBRAZO tienen sensor.
int articulacionConSensor() {
  int i = leerArticulacion(strtok(NULL, " "));
  if (i < 0 || i >= NUM_PID) { Serial.println(F("ERR ART")); return -1; }
  return i;
}

// CAL <ART> mV1 g1 mV2 g2  ·  CAL <ART> (consulta)
void cmdCal() {
  if (!adsPresente) { Serial.println(F("ERR NOSENSOR")); return; }
  int i = articulacionConSensor();
  if (i < 0) return;
  char *a = strtok(NULL, " ");
  if (a == NULL) {
    Serial.print(F("CAL "));
    Serial.print(NOMBRES[i]);
    if (!calHecha[i]) { Serial.println(F(" NO")); return; }
    for (uint8_t k = 0; k < 4; k++) { Serial.print(' '); Serial.print(calPuntos[i][k]); }
    Serial.println("");
    return;
  }
  long v[4];
  bool ok = leerEntero(a, v[0]);
  for (uint8_t k = 1; k < 4; k++) ok = ok && leerEntero(strtok(NULL, " "), v[k]);
  if (!ok || strtok(NULL, " ") != NULL) { Serial.println(F("ERR ARGS")); return; }
  long dMv = v[2] - v[0], dG = v[3] - v[1];
  if (v[0] < 0 || v[0] > SENSOR_MAX_MV || v[2] < 0 || v[2] > SENSOR_MAX_MV || v[1] < 0 || v[1] > 180 ||
      v[3] < 0 || v[3] > 180 || labs(dMv) < 100 || labs(dG) < 10) {
    Serial.println(F("ERR RANGO"));
    return;
  }
  pidOn[i] = false;                      // con otra calibración, el PID se vuelve a encender a mano
  for (uint8_t k = 0; k < 4; k++) calPuntos[i][k] = (int)v[k];
  calB[i] = (float)dG / (float)dMv;
  calA[i] = v[1] - calB[i] * v[0];
  calHecha[i] = true;
  if (!detenido) escribirServo(i, posActual[i]);
  Serial.println(F("OK"));
}

// PID <ART> kp ki kd  ·  PID <ART> OFF  ·  PID OFF
void cmdPid() {
  if (!adsPresente) { Serial.println(F("ERR NOSENSOR")); return; }
  char *primero = strtok(NULL, " ");
  if (primero != NULL && strcmp(primero, "OFF") == 0) {
    for (uint8_t i = 0; i < NUM_PID; i++) {
      if (pidOn[i] && !detenido) escribirServo(i, posActual[i]);
    }
    apagarPid();
    Serial.println(F("OK"));
    return;
  }
  int i = leerArticulacion(primero);
  if (i < 0 || i >= NUM_PID) { Serial.println(F("ERR ART")); return; }
  char *a = strtok(NULL, " ");
  if (a != NULL && strcmp(a, "OFF") == 0) {
    if (pidOn[i] && !detenido) escribirServo(i, posActual[i]);
    pidOn[i] = false;
    Serial.println(F("OK"));
    return;
  }
  float g[3];
  bool ok = leerDecimal(a, g[0]) && leerDecimal(strtok(NULL, " "), g[1]) && leerDecimal(strtok(NULL, " "), g[2]);
  if (!ok || strtok(NULL, " ") != NULL) { Serial.println(F("ERR ARGS")); return; }
  if (!(g[0] >= 0 && g[0] <= 5 && g[1] >= 0 && g[1] <= 5 && g[2] >= 0 && g[2] <= 0.5)) { Serial.println(F("ERR RANGO")); return; }   // así también rechaza NAN
  if (!calHecha[i]) { Serial.println(F("ERR NOCAL")); return; }
  if (detenido) { Serial.println(F("ERR STOPPED")); return; }
  pidPrimero[i] = true;
  pidMalas[i] = 0;
  refAntes[i] = posActual[i];
  pidCamino[i] = false;
  if (millis() - pidDesde >= PID_ESPERA_MS && !lecturaPosible(i, posActual[i])) {
    avisarSensor(i, false);
    return;
  }
  kp[i] = g[0];
  ki[i] = g[1];
  kd[i] = g[2];
  pidOn[i] = true;
  Serial.println(F("OK"));
}

// PIDS <encendidos> <3 referencias> <3 medidos o NA> <3 órdenes>
void cmdPidStat() {
  if (!adsPresente) { Serial.println(F("ERR NOSENSOR")); return; }
  Serial.print(F("PIDS "));
  for (uint8_t i = 0; i < NUM_PID; i++) Serial.print(pidOn[i] ? '1' : '0');
  for (uint8_t i = 0; i < NUM_PID; i++) { Serial.print(' '); Serial.print(posActual[i], 1); }
  for (uint8_t i = 0; i < NUM_PID; i++) {
    Serial.print(' ');
    if (calHecha[i] && sensorMv[i] >= 0) Serial.print(aGrados(i, sensorMv[i]), 1);
    else Serial.print(F("NA"));
  }
  for (uint8_t i = 0; i < NUM_PID; i++) { Serial.print(' '); Serial.print(ordenServo[i], 1); }
  Serial.println("");
}
#else
bool pidManda(uint8_t) { return false; }
void pasoPid() {}
void apagarPid() {}
void cmdCal() { Serial.println(F("ERR NOSENSOR")); }
void cmdPid() { Serial.println(F("ERR NOSENSOR")); }
void cmdPidStat() { Serial.println(F("ERR NOSENSOR")); }
#endif

# Para Alex: cómo seguir con el banco EEZYbot

Escrito el 5 dic 2026, cuando te pasaron el proyecto. Dice cómo vamos, qué falta y qué nos falta saber de ti.
Aquí, «quien empezó» es quien te mandó este zip.
Las preguntas están aparte, en [PREGUNTAS_PARA_ALEX.md](PREGUNTAS_PARA_ALEX.md), con espacio para que escribas
las respuestas.

Lo que este archivo no sabe: quién tiene el robot y la placa, si eres del mismo grupo (los nombres están en la portada
del informe), cómo ubicar a quien empezó si hace falta preguntarle algo y quién es «el ING» que podría soldar el
sensor. Es la pregunta A7: contéstala primero.

Antes de cambiar código que dependa del robot real (canales, pines, servos, medidas, sentido de giro, placa del
PID), revisa `PREGUNTAS_PARA_ALEX.md`: si una respuesta está vacía, consúltala con Alex y anótala ahí.

---

## 0. Para la expo del 11 dic: el PID de las tres articulaciones (9 dic 2026)

Tu informe del 9 dic cambió el pedido: el profesor quiere el PID en **base, brazo y antebrazo**, desde la web, con
gráficas y comparando con y sin PID. Ya está hecho, **probado solo con el simulador** y con el firmware compilado en la
PC (y para NodeMCU, D1 mini, UNO y Nano, sin avisos). Nunca corrió en tu placa: mañana es la primera vez.

**Qué cambió**

- **9 dic, noche: firmware 0.4.** Con lo que se vio en la videollamada, el BRAZO quedó invertido en la web y el límite del
  codo pasó a ser la suma ANTEBRAZO + BRAZO (210 a 327): con la resta, 100/100 llevaba la pinza al suelo. Hay que subir
  el 0.4 a la placa; con el 0.3 la web no conecta y avisa. Detalle en la sección de pendientes («Sentido de giro»).
- El firmware de la web, `firmware/eezybot_fw/eezybot_fw.ino`, pasó a la **versión 0.3** y trae los tres PID
  (`CAL`, `PID`, `PIDSTAT`: ver la sección 6 de `README.md`). El PID corre en el ESP8266 cada 20 ms: la web solo
  manda la referencia, la calibración y las ganancias, y grafica. Ya no hace falta `lab_dinamica.ino`.
- **Arranca con los servos sueltos**, como pediste: al encender o reiniciar la placa nada se mueve hasta *Reactivar*
  (y entonces cada servo va a su HOME). Ver la sección 8.
- **Brazo en A1 y antebrazo en A2:** estaban cruzados y cambiaste los cables del ADS1115. El firmware ya lo tiene así
  (`SENSOR_CANALES = {0, 1, 2}`); hay que volver a subirlo. Si al mover el brazo cambia el número del antebrazo en la
  «Ficha» de sensores (página Control), cámbialo a `{0, 2, 1}`.
- Página nueva **PID** en la web, con la articulación elegida arriba:
  - **Calibrar el sensor**: dos poses, cada una con su ángulo real medido con transportador.
  - **Calibración automática** (nueva, la pediste el 9 dic): **Barrer** recorre la articulación de punta a punta de a
    5, 10 o 15°, anota el voltaje en cada ángulo, dibuja los puntos con la recta y guarda la calibración sola (y un CSV
    `reportes/pid/<fecha>_barrido_<ART>.csv` con ángulo y mV, útil para el informe). El brazo y el antebrazo no salen del
    límite del codo: la otra articulación se queda donde está. **Ojo:** el ángulo que anota es el que se le ordena al
    servo, no el que mide un transportador; si el servo se queda corto unos grados, esa diferencia no se ve, el PID no
    la corrige y el ensayo sin PID sale sin error. **Por eso, después de barrer, hay que medir una vez:** deja la
    articulación quieta con los diales, mide el ángulo con transportador, escríbelo en «Ángulo medido» y aprieta
    **Corregir**. La recta se corre lo que haga falta (la web dice cuánto). Una vez por articulación.
  - **Ganancias**: Kp, Ki, Kd y tolerancia, por articulación (se guardan en `config/pid.json`). Las de partida
    ahora son **`0.5 1.5 0`** y ±2° (antes `1 1 0`, que hacía pasarse al brazo): salen de un modelo del servo, **no
    están probadas en el robot**. Si ya tenías guardadas otras, cámbialas a mano a 0,5 / 1,5 / 0. No subas Kp a 1,5 o
    más (oscila) y deja Kd en 0.
  - **PID externo**: el interruptor lo enciende y lo apaga.
  - **En vivo**: referencia, medido, orden al servo y error de los últimos 15 s.
  - **Ensayo**: el mismo escalón dos veces, sin PID y con PID, 3 s cada uno. Muestra las dos respuestas (ángulo,
    error u orden), una tabla con MAE, RMSE, error máximo, error final, tiempo de subida, de establecimiento y
    sobreimpulso, y el botón **CSV** con las columnas de tu informe (`tiempo_ms, articulacion, modo,
    referencia_deg, angulo_real_deg, error_deg, voltaje_V, orden_servo_deg, Kp, Ki, Kd`). También guarda el CSV y un
    JSON en `reportes/pid/`.
- **Arreglos del 10 dic (tras el pataleo con PID):** el firmware 0.4 espera a que el ADS1115 termine cada lectura y
  comprueba que sea del canal pedido (antes, a veces el antebrazo leía el voltaje del brazo), y usa la mediana de las 5
  últimas, así que un pico suelto no llega al PID. Además, tras un escalón, el PID no empuja mientras el servo va en
  camino (antes se sumaba al servo y el brazo se pasaba unos 15°), y un escalón grande ya no apaga el PID. **Hay que
  volver a subir el firmware y volver a Barrer las tres articulaciones** (las calibraciones viejas se tomaron con lecturas
  mezcladas; la web avisa si una no cuadra).
- Protecciones del firmware: la corrección no pasa de ±15°; la orden no sale de los límites ni del codo; integral
  limitada (anti-windup); derivada sobre lo medido. Si un sensor da una lectura imposible (sin respuesta, pegada a 0
  o a 4,1 V, muy lejos de la referencia o un salto que el servo no puede dar), ese paso mantiene la última corrección; si sigue así 100 ms,
  **apaga solo el PID de esa articulación**, el brazo sigue en su referencia sin soltarse y la web avisa (lo pediste el
  10 dic; antes soltaba todos los servos). Casi siempre es la calibración: vuelve a calibrar ese sensor. `STOP`, el PARO y el watchdog apagan los tres PID.
- La base: con los servos sueltos tu A0 daba 0,09 V, y con pulsos, de 1,0 a 1,9 V. Parece que el MG996R solo alimenta
  su potenciómetro mientras recibe pulsos. Por eso el PID espera 300 ms después de *Reactivar*, y **la base se calibra
  con el servo sujeto** (moviéndola con los diales, no a mano).

**Qué hacer el 10 dic, en orden** (con la mano cerca del corte de la fuente)

1. Subir `firmware/eezybot_fw/eezybot_fw.ino` a la NodeMCU con el Arduino IDE (placa «NodeMCU 1.0», núcleo esp8266;
   no hace falta ninguna biblioteca). En el Monitor Serie a **115200** debe salir `READY EEZYBOT-FW 0.4`. Cerrar el
   Monitor Serie. Ojo: tus programas usaban 9600 baudios; este usa 115200.
2. `.venv/Scripts/python -m eezybot web` (en Windows), conectar. La placa arranca con los servos sueltos («Servos
   sueltos» abajo): deja el brazo cerca de HOME y aprieta **Reactivar**. Ir a **Control**: mover cada articulación 5° con los
   diales y comprobar que se mueve la que corresponde y que su número cambia en la Ficha de sensores.
3. **Calibración** (la página de siempre): buscar los límites de cada articulación en grados de servo y guardar. Tus
   límites (base 90 a 180, brazo 0 a 100, antebrazo 0 a 80) están en tus ángulos, no en los del servo.
4. Página **PID**, para cada articulación: **Barrer** (calibración automática, con la otra articulación cerca de HOME y
   el recorrido libre) y después **Corregir** con un ángulo medido con transportador: lo más fácil es el brazo
   **vertical** (escribe 90) y el antebrazo **horizontal** (escribe 175, el valor que usa la web; ver H7 de
   `PREGUNTAS_PARA_ALEX.md`). En la base, de frente (90). Si la recta sale con R² bajo
   (menos de 0,99) o casi plana, el cable del potenciómetro está mal. A mano, sin barrido: llevarla con los diales a una pose, medir con transportador el ángulo en la
   escala de los diales (BASE 90 al frente, BRAZO 90 vertical, ANTEBRAZO 175 horizontal, estimado), escribirlo y **Punto 1**;
   otra pose a 30° o más de la primera y **Punto 2**. Debería dar unos 10 mV/° en la base y unos −14 mV/° en el brazo
   y el antebrazo.
5. Encender el PID de una articulación con un escalón chico (10°) y mirar *En vivo*. Si oscila o zumba: PARO, bajar
   Kp. Después, **Ensayar** con escalones de 20 a 30° y descargar el CSV de cada articulación para el informe.

Los números del simulador son inventados (su servo se queda corto 3 a 4° a propósito, para que se vea qué corrige el
PID): **no los pongas en el informe como mediciones**. La web lo avisa debajo de la tabla.

## 1. Para empezar (15 minutos, sin robot)

1. Descomprime la carpeta donde quieras (mejor en una ruta corta, sin OneDrive).
2. Instala **Python 3.9 o más nuevo** (<https://www.python.org/downloads/>). En Windows marca
   **"Add python.exe to PATH"**.
3. Doble clic en `instalar.bat` (Windows) o `instalar.command` (Mac), **ya con el zip descomprimido** (si lo abres
   desde adentro del zip no encuentra sus archivos). Crea la carpeta `.venv` e instala lo necesario, también lo del
   laboratorio de dinámica.
4. Doble clic en `iniciar-simulador.bat` / `iniciar-simulador.command`: se abre la web con un **robot simulado**.
   Mueve los diales, mira la maqueta 3D y corre las pruebas. Nada de esto toca un robot.

`INICIO_RAPIDO.md` tiene la misma guía con más detalle para la parte con el robot.

---

## 2. Qué es esto

Software para hacer las pruebas de funcionamiento del **EEZYbotARM MK1** del curso de Robótica, en lugar del LabVIEW
del video de referencia (<https://www.youtube.com/watch?v=r0965C587mE>). Tiene cinco partes:

| Parte | Dónde | Para qué |
|---|---|---|
| Firmware del banco | `firmware/eezybot_fw/` | Va en la placa. Recibe órdenes por USB, cuida los límites, tiene PARO y watchdog |
| Programa en Python | `eezybot/` | Habla con la placa, corre las 9 pruebas, hace los reportes, la cinemática y sirve la web |
| Interfaz web | `interfaz/` (código) y `eezybot/web/app/` (compilada) | Mover el robot, ver la maqueta 3D, correr pruebas, calibrar, consola |
| Laboratorio de dinámica | `dinamica/` y `firmware/lab_dinamica/` | El Lab 01 del curso (modelo, trayectorias, ensayos, informe Word) y el **PID** |
| Simulador | `eezybot/simulador.py` | Copia exacta del firmware en Python: con él se probó todo |

---

## 3. Cómo vamos (5 dic 2026)

**Nada se ha corrido todavía con el robot real.** Todo está probado con el simulador y con el firmware compilado
en la computadora.

| Qué | Estado | Cómo está comprobado |
|---|---|---|
| Firmware del banco 0.2 (Arduino Uno/Nano/Mega) | Hecho | Compila (Uno 37 %, Nano 39 %, RAM 30 %). `verificar.py`: 77 órdenes iguales al simulador, 0 diferencias |
| Firmware con **ESP8266 + PCA9685** (la placa real) | Hecho, **sin probar** | Compilado con el núcleo esp8266 3.1.2 para NodeMCU y D1 mini el 9 dic 2026, sin avisos, y corrido en la PC con un `Wire` de mentira. **Nunca se subió a la placa** |
| Lectura de los potenciómetros con el **ADS1115** (orden `SENSORS`, `eezybot sensores`) | Hecho, **sin probar** (9 dic 2026) | Base, brazo y antebrazo en A0, A1 y A2, igual que en tus programas. Probado en la PC con un I2C de mentira y compilado para NodeMCU; falta la placa. La web todavía no lo muestra |
| Programa en Python y las 9 pruebas | Hecho | 154 tests pasan (~25 s) |
| Interfaz web (estilo «Noche») | Terminada | Las 7 partes del diseño las eligió quien empezó, una por una (ver sección 9) |
| Cinemática directa e inversa (`donde`, `ir`) | Hecha | Con el simulador. Supone el sentido de giro de los servos y la altura de la base |
| Maqueta 3D igual al robot | Hecha | La base está **estimada de fotos** (falta medirla con regla) |
| Lab de dinámica, sesiones 1 y 2 | Hechas por cálculo | Las masas salen del CAD: no se pesó nada |
| Lab de dinámica, sesión 3 | **Simulada** | No hay ninguna medición real. El informe la marca como simulada |
| **PID del antebrazo** (lo exige el curso) | Firmware hecho solo para **Arduino UNO** y probado solo en simulación | Falta decidir la placa y adaptar el Python del laboratorio a un solo sensor (ver sección 5) |
| Informe Word del Lab 01 | Del 30 nov, desactualizado | No tiene el PID y describe hardware viejo (ver sección 6) |

---

## 4. Lo que falta, en orden

1. **Responder las preguntas** de [PREGUNTAS_PARA_ALEX.md](PREGUNTAS_PARA_ALEX.md). Las de la parte A (quién tiene
   el robot, placa, canales, fuente, con qué placa va el PID, fecha de entrega y si el Lab 01 ya se entregó) deciden
   todo lo demás.
2. **Decidir con qué placa se hace el PID** (sección 5). Es lo más urgente para el curso.
3. **Primera vez con el robot**: seguir `INICIO_RAPIDO.md`. En resumen: cableado y
   fuente, instalar el núcleo esp8266 y subir el firmware, ver `READY EEZYBOT-FW 0.4`, `puertos` y `ping`, comprobar
   que cada canal mueve la articulación que corresponde y hacia dónde gira cada servo, calibrar en la pestaña
   Calibración y correr las pruebas (primero las cuatro de seguridad).
   El firmware ya compila para la NodeMCU y la D1 mini (comprobado el 9 dic 2026); falta subirlo y probarlo en la placa.
4. **Sensor del PID**: soldar el cable al potenciómetro interno del servo del antebrazo (sección 5).
5. **Calibrar el sensor y hacer los ensayos del PID** con el robot.
6. **Poner al día el informe**, agregar el PID, pesar las piezas y grabar el video de ejecución (sección 6).
7. **Medir la base con regla** y cambiar las medidas estimadas (sección 7).
8. Lo menor: la lista de errores conocidos (sección 10).

---

## 5. El PID (lo pide el curso)

**Lo que dijo el profesor** (5 dic): basta con el PID en **una sola articulación**. "Estamos sobre el tiempo".
Se eligió el **antebrazo**.

**Lo que hay hecho**

- `firmware/lab_dinamica/lab_dinamica.ino` (saluda `READY LAB-DINAMICA 1.2`) tiene el PID del antebrazo. Se enciende
  con `PID kp ki kd adc1 ang1 adc2 ang2` y se apaga con `PID OFF`. Arranca apagado y **se apaga solo cada vez que la
  placa se reinicia** (el UNO se reinicia al abrir el puerto). Corrige como mucho ±15°, respeta los límites del
  antebrazo (80 a 180) y del codo (antebrazo + brazo de 210 a 327, desde la 1.3) y solo actúa durante `TRAY` y hasta 3 s después.
- Si el sensor da una lectura imposible **durante `TRAY`**, suelta los servos (el brazo puede caer) y responde
  `ERR SENSOR`. Si la lectura es imposible al encender el PID, solo responde `ERR SENSOR` y no lo enciende.
- El firmware acepta Kp y Ki de 0 a 5 y Kd de 0 a 0.1, con punto decimal (`0.02`, nunca `0,02`). **No impide
  Kp = 4**, que en la simulación oscila: esa protección es solo el consejo de no usarlo.
- `.venv/bin/python -m dinamica pid` simula el antebrazo subiendo de 120° a 150° con 20 g y compara ganancias. La
  simulación da como mejor `1 1 0.02`, casi igual a `1 1 0`. Para el robot real se recomienda empezar por `1 1 0`
  porque, sin la parte derivativa (Kd), no amplifica el ruido del potenciómetro. Orden para el robot: `1 0 0`, después
  `1 1 0` y al final `1 1 0.02`, sin carga, despacio y con la mano cerca del corte de la fuente.
- Los tests `tests/test_pid.py` compilan el firmware en la PC (necesitan clang++ o g++; si no hay, se saltan).

**Ya funciona con el ESP8266 (9 dic 2026).** El mismo `lab_dinamica.ino` sirve en las dos placas y elige solo al
compilar:

| Placa | Servos | Sensores | Unidades de las lecturas |
|---|---|---|---|
| ESP8266 (tu NodeMCU) | PCA9685: base 0, brazo 1, antebrazo 2, pinza 3 | ADS1115: brazo en A1, antebrazo en A2 | mV (0 a 4096) |
| Arduino UNO | pines D5, D3, D4, D2 | A0 (brazo) y A1 (antebrazo) del UNO | cuentas (0 a 1023) |

Con el ADS1115 se leen el brazo y el antebrazo, así que el Python del laboratorio (pensado para dos sensores) sirve tal
cual: `calibrar` guarda los mV y `dinamica pid` arma la orden `PID` con ellos. Diferencias con el UNO: el pulso del servo
avanza de a 0,46° (pasos del PCA9685), y la placa puede no reiniciarse al abrir el puerto, así que el PID puede seguir
encendido de una sesión anterior (`PID OFF` lo apaga). Se probó con los tests en la PC (las dos ramas, con un PCA9685 y
un ADS1115 de mentira) y compila sin avisos para NodeMCU, D1 mini y UNO; **nunca se probó en la placa**. Antes, los
sensores del brazo y del antebrazo tenían que medir bien: con tu medición del 9 dic a la noche ya está comprobado
(última medición, 23 h, con los cables ya derechos: brazo en A1, unos −13,9 mV/°; antebrazo en A2, unos +15,9 mV/°; datos en
`traspaso/mediciones/sensores_2026-12-09_noche.csv`).

**Capturar un ensayo con PID** (desde el 9 dic 2026): `capturar --pid KP KI KD` enciende el PID justo antes del
ensayo, con los números de tu calibración, y lo guarda con `_pid1-1-0` (por ejemplo) al final del nombre; el CSV crudo
trae además la orden corregida del antebrazo. Sin `--pid`, `capturar` lo apaga por si quedó encendido de antes. No
acepta Kp de 4 o más (oscila en la simulación) ni ganancias fuera de rango, exige el sensor del antebrazo calibrado y,
si la placa responde `ERR SENSOR` al encenderlo, corta sin mover nada:

```bash
.venv/bin/python -m dinamica capturar --duracion 3 --carga 0 --ensayo 1 --pid 1 0 0
```

**El sensor elegido**: el potenciómetro que el servo MG90S del antebrazo trae adentro. Se suelda un cable a su pata del
medio (el cursor) y se lleva a la placa.

| Placa | Cableado del sensor |
|---|---|
| NodeMCU o Wemos D1 mini (ESP8266) | Cursor → **resistencia de 220 kΩ en serie** (sirve de 180 a 270 kΩ, nunca menos) → A0. Tierra común |
| Arduino UNO | Cursor directo a **A1**, sin resistencia. Tierra común |

- Del potenciómetro interno **solo se suelda el cable del medio**. Las dos patas de las orillas ya van conectadas
  dentro del servo: nunca las lleves a la placa. (El encabezado de `lab_dinamica.ino` y el informe hablan de
  potenciómetros externos con los extremos a 5 V y GND: eso no vale para el del servo.)
- **Deja la fuente de los servos en 5 V.** El potenciómetro se alimenta del servo, así que con más voltaje la placa
  puede recibir de más: el chip del ESP8266 lee hasta 1 V (con 220 kΩ y el divisor de la placa, 5 V llegan como
  0,93 V) y A1 del UNO, hasta 5 V. Antes de conectar el cable a la placa, mide con el multímetro (entre el cable y GND)
  el voltaje máximo girando el servo: tiene que dar 5 V o menos.
- El camino con 220 kΩ **solo es seguro en una NodeMCU o una Wemos D1 mini**, que traen un divisor de voltaje en A0. En
  un módulo ESP-12 suelto, A0 aguanta cerca de 1 V y se quema.
- En el eje del hombro no cabe un potenciómetro externo: los dos extremos tienen servo (se revisó en los STL).
- Plan B: un potenciómetro B10K externo en el codo (cuerpo en la pieza 006, eje en la 005), con un soporte impreso.
  Otra opción es comprar un servo FEETECH FS90-FB, que ya trae ese cable.
- Si la lectura salta con el servo quieto, es probable que el servo alimente su potenciómetro a pulsos: pasar al plan B.

**La guía para soldar** está en `dinamica/guia_potenciometro/` (7 imágenes y un `LEEME.md`). **Son dibujos hechos con IA, no fotos**:
el paso 7 muestra el camino del ESP8266 (A0 con 220 kΩ); con el UNO el cable va directo a A1. En el paso 7, A0 y GND no
están donde van en la placa real (guíate por lo impreso en tu placa); en el paso 5 la plaquita sale girada respecto
del paso 3; los valores del multímetro son de ejemplo. La foto real de referencia es el paso 4 de la guía de
Instructables "Using SG90 or MG90 Servo Feedback Modification for Demonstrations With Arduino". Antes de soldar: con el
multímetro, entre las dos patas de las orillas tiene que marcar siempre lo mismo y la del medio tiene que cambiar al
girar el eje. Quien empezó dijo que hay cautín y estaño y que "el ING" podría soldar.

**Cómo se corre** (desde la carpeta del proyecto; en Windows cambia `.venv/bin/python` por `.venv/Scripts/python`):

```bash
.venv/bin/python -m dinamica pid                      # ajuste simulado del PID (con calibración, muestra la orden PID lista)
.venv/bin/python -m dinamica calibrar                 # con la placa: calibra el sensor (crea dinamica/lab/calibracion_lab.json)
.venv/bin/python -m dinamica capturar --duracion 3 --carga 0 --ensayo 1
.venv/bin/python -m dinamica analizar
```

**Probar el PID a mano** (sin `capturar`), con `lab_dinamica` en la placa (ESP8266 o UNO). Con el
ESP8266, si el Monitor Serie no muestra el `READY`, aprieta el botón RST de la placa:

1. Calibra el sensor (`calibrar`) y corre `python -m dinamica pid`: al final muestra la orden `PID` con los cuatro
   números de tu sensor (`adc1 ang1 adc2 ang2`).
2. Abre el Monitor Serie del Arduino IDE a 115200 baudios con el final de línea en "Nueva línea". Espera
   `READY LAB-DINAMICA 1.2`.
3. Escribe `PID 1 0 0 adc1 ang1 adc2 ang2` (con tus números). Debe responder `OK`.
4. Escribe `TRAY 3000 90 90 120 0 90 90 150 0`: el brazo va despacio a antebrazo 120, espera 1 s y sube a 150 en 3 s.
   **No escribas nada mientras se mueve**: cualquier cosa que llegue lo detiene y suelta los servos. Termina con `FIN`
   y sigue corrigiendo 3 s más. Las líneas `D,...` muestran la referencia, las lecturas y, al final, la orden del
   antebrazo.
5. Repite con `1 1 0` y después con `1 1 0.02`. Para apagarlo: `PID OFF`.

`lab_dinamica` se sube con el Arduino IDE o con `arduino-cli` a mano: `eezybot firmware subir` solo sube el firmware
del banco. Cuando la placa tiene `lab_dinamica`, el banco y la web no funcionan; para volver, se sube otra vez
`eezybot_fw`. Más detalles en `dinamica/README.md`.

---

## 6. El informe del Lab 01

- Se genera con `dinamica/informe/generar_informe.js` a partir de `dinamica/resultados/`. **Se edita el .js y se
  regenera**, no el .docx a mano: `cd dinamica/informe && npm install && node generar_informe.js` (pide Node.js).
- Formato que se pidió: APA 7, Times New Roman, texto en blanco y negro, tablas sin colores, todo justificado
  y con citas. La sesión 3 va marcada como **SIMULADA** (lo eligió el 1 dic).
- Desactualizado: dice que `lab_dinamica` usa 26 %/21 % de memoria del UNO (hoy 34 %/24 %), cuatro servos SG90 (son MG90S y un MG996R en la base),
  Arduino con pines 2 a 5 (es ESP8266 + PCA9685), dos potenciómetros en el hombro, "el brazo no estaba ensamblado"
  (ya lo está), no menciona el límite del codo, y la portada dice "2 de septiembre de 2026".
- Falta: una sección del PID (los resultados simulados están en `dinamica/resultados/pid_simulado/`), pesar las piezas
  y los servos (`masas_medidas_g` en `dinamica/datos/parametros.json`, hoy todo `null`) y grabar el video de ejecución
  (las conclusiones lo dan como pendiente).
- El modelo de dinámica usa los datos de un SG90 (`dinamica/datos/parametros.json`, clave `servo`). Si se confirman
  los MG90S, hay que cambiarlos y volver a correr `sesion1`, `sesion2` y `pid`.
- La guía del curso en PDF ("guia robotica.pdf") no está en el proyecto: si la tienes, agrégala.
- La portada trae los nombres del grupo.

---

## 7. El robot real, según las fotos y lo que contó quien empezó

**Lo que dijo quien empezó (5 dic)**: placa **ESP8266** con módulo **PCA9685**; servo de la base **MG996R**; brazo,
antebrazo y pinza **MG90S**; fuente de 5 V que "se puede regular" (no dijo los amperes); servos de 0 a 180°; todavía
sin potenciómetros; los dos servos del hombro van a ser los MG90S negros.

**Lo que se ve en las fotos del 5 dic** (en `traspaso/fotos_robot/`):

- Piezas normales del MK1, blancas, con pernos metálicos y arandelas anchas.
- La **base no es la del MK1**: dos discos (~160 mm) unidos por 4 columnas y, encima, un plato que gira (~100 mm) con
  el borde levantado. La torre va atornillada directo al plato (no usa la pieza 011).
- El **servo de la base no se ve** en ninguna foto: entre los discos solo hay superficies blancas y un cable.
- La pinza tiene un **SG90 azul** y uno de los servos del hombro todavía es azul.
- El triángulo del codo (pieza 006) está **bien montado** (pata larga hacia atrás). En un video del 2 dic parecía al
  revés; revísalo si se vuelve a desarmar.

**Medidas estimadas** que hay que cambiar cuando se midan con regla (error probable: ±6 mm en diámetros y ±3 mm en
alturas): discos de 160 mm y 8 mm de grosor, 47 mm de la mesa al disco de arriba, plato de 100 mm y 18 mm de alto, y
la torre apoyada a **63 mm** de la mesa. Esa última es la que importa: la usa la cinemática. Viven en `BASE_REAL`
(`interfaz/src/tres/brazo.ts`) y `plato_sobre_mesa` (`eezybot/cinematica.py`); un test exige que coincidan. Después de
cambiarlas: `cd interfaz && npm install && npm run build`.

**Comprobación rápida con una regla**: con el robot en HOME (BASE 90, BRAZO 90, ANTEBRAZO 150), el modelo dice que el
punto de agarre de la pinza (entre los dedos, a media altura y 10 mm antes de la punta) queda en X 131,6 mm (adelante),
Y −1,9 mm y Z 153,8 mm (altura). X e Y se miden desde el centro del plato que gira; Z, desde la mesa. Si la medida real da muy distinto, algo de lo supuesto está mal (base, sentido de giro o ángulos de
referencia). Compáralo con `.venv/bin/python -m eezybot donde 90 90 150`.

**La pieza `compartir/Base_MG996R.stl`**: es la base original del MK1 (pieza 010) agrandada para que entre un MG996R
(diseñada el 9 nov en Onshape; el código está en `traspaso/base_mg996r/`). El 3 dic se vio que la base del robot es
otra (la de los discos), pero no se sabe si esta pieza va escondida adentro sosteniendo el servo. Nadie la probó en
un slicer. Copia en Onshape, se ve sin cuenta:
<https://cad.onshape.com/documents/0270de70f00c4c02939a576c/w/764042ddfd1e9247343f5ff6/e/11d01b8b0bedfd59f03491d9>

---

## 8. Cuidados con el robot real

- **Al encender, la placa deja los servos sueltos** (firmware 0.3, como pediste): el brazo no se mueve, pero puede caer por
  su peso, así que apóyalo. Recién al apretar *Reactivar* en la web (o `ENABLE`) los servos **saltan de golpe a HOME**
  (BASE 90, BRAZO 90, ANTEBRAZO 150, GRIPPER 0): deja el brazo cerca de esa pose antes. Las órdenes sueltas de la CLI
  (`mover`, `home`, `gripper`, `ir`) los activan solas y lo avisan.
- **PARO** (la tecla roja "esc" de la web, la tecla Esc o la orden `STOP`) y el watchdog **sueltan** los servos: el
  brazo puede caer por su peso. Al *Reactivar* vuelve de golpe a la posición en que iba cuando se apretó PARO (aunque
  el brazo haya caído), no al destino que se había pedido. Si la paleta de órdenes está abierta, el primer Esc solo la
  cierra: usa la tecla roja.
- En **Calibración**, *Probar* acepta cualquier ángulo de 0 a 180 para buscar los topes reales: mientras se mueve no lo
  frenan ni los límites de esa articulación ni el del codo. Escribe ángulos a 5-10° del actual.
- Si el PCA9685 no está conectado o tiene otra dirección, el firmware **igual dice READY y OK** y no se mueve nada.
- **Fuente**: 5 V y **4 a 5 A** con un MG996R y tres MG90S (2 A se queda corto). Con una
  fuente chica la placa se reinicia (la prueba de resistencia lo detecta) y los servos tiemblan. Nunca alimentes los
  servos desde la placa. Tierra común y un capacitor de 470 a 1000 µF.
- No uses `ir` (llevar la pinza a un punto) con el robot real hasta comprobar hacia dónde gira cada servo (paso 4 de
  `INICIO_RAPIDO.md`).
- El puerto USB es de **un solo programa a la vez**: cierra el Monitor Serie del Arduino IDE antes de abrir la web.

---

## 9. La web: cómo se eligió el diseño

A quien empezó la primera versión le pareció "muy IA", así que eligió cada parte del diseño, de a una, entre opciones reales
(muchas de 21st.dev): estilo «Noche» (vidrio, claro de día y negro de noche), distribución «Pupitre» (menú a la
izquierda y PARO grande abajo), diales con la pinza como un círculo, botones «Tecla» (todo es una tecla de teclado, el
PARO es la única roja), gráfica «Tiras», conexión «Testigo» (una luz que dice si ve la placa) y la consola «Monitor».
Pruebas y Calibración quedaron como estaban.

Si hay que cambiar algo del diseño: no lo rediseñes por tu cuenta. Prepara dos o tres opciones simples de esa sola
parte en el taller (`/?taller`, carpeta `interfaz/src/taller/`), **incluye siempre la opción «Como está»** y deja que
se elija. Las opciones complicadas se rechazaron.

Para que los cambios en `interfaz/src` se vean hay que recompilar: `cd interfaz && npm install && npm run build`
(Node 20.19 o 22.12 en adelante). Si no tocas la web, no necesitas Node: la versión compilada ya viene en el zip.

---

## 10. Errores conocidos y detalles

- **Pinza con mínimo mayor que 0**: si se calibra la pinza con `min > 0`, `ir` y los movimientos de varias
  articulaciones fallan con `ERR LIMIT GRIPPER` hasta mover la pinza o mandar HOME (`Brazo.mover_varias` reenvía la
  posición actual, que queda fuera del rango), y vuelve a pasar cada vez que la placa se reinicia (la pinza arranca en
  0). Hoy no pasa porque el mínimo es 0. Arreglarlo sin aflojar los límites, igual en firmware
  y simulador.
- Un solo rango de pulsos (500 a 2400 µs) para los 4 servos, incluido el MG996R. Si la base zumba en los extremos, hay
  que hacerlo por articulación (y cambiar el `Servo.h` de mentira de `herramientas/firmware_en_pc/`).
- Sentido de giro (9 dic 2026, visto en la videollamada): el BRAZO va al revés de lo supuesto (al subir los grados se
  inclina hacia adelante) y el ANTEBRAZO no. Quedó BRAZO −1 y ANTEBRAZO 1, el antebrazo horizontal en 175 (estimado) y el
  límite del codo como **suma** ANTEBRAZO + BRAZO entre 210 y 327 (firmware 0.4: hay que volver a subirlo). Confirmarlo
  en pasos chicos y medir el horizontal con escuadra. Para la BASE no hay constante: si gira al revés hay que agregarla.
- `VistaPlano.tsx` tiene el 90 del brazo escrito a mano en dos lugares y ningún test lo revisa.
- La dinámica usa otra conversión de ángulos (`servo_a_articulacion` en `dinamica/datos/parametros.json`: BRAZO 18,
  ANTEBRAZO 155) que la cinemática (BRAZO 90 vertical, ANTEBRAZO 175 horizontal, estimado). Unificarlas cuando se mida el brazo.
- `verificar.py` no cubre la rama del PCA9685, y nadie comprobó si el ESP8266 se reinicia al abrir el puerto.
- (Resuelto el 9 dic 2026: la página Control tiene el panel «Ir a un punto», con X, Y, Z.)
- En la Consola, en tablet y celular, la tecla Tab pasa por los filtros antes que por los atajos.
- `Pruebas.tsx` tiene un color fijo de respaldo en la franja de preguntas (contra la regla 5).
- `dinamica/resultados/sesion2/` tiene archivos viejos que ya nadie usa (`*_T1p5s_*`, `componentes_*.png`,
  `trayectoria_T*.png`, `comparacion_condiciones.png`, `picos_teoricos.csv`, `tabla4_resultados_simulacion.csv`).

---

## 11. Qué hay en `traspaso/` y qué no vino

- `traspaso/fotos_robot/`: las 6 fotos del robot del 5 dic.
- `traspaso/videos/`: dos videos del robot (2 y 5 dic).
- `traspaso/maqueta-vs-fotos.jpg`: comparación entre las fotos y la maqueta 3D.
- `traspaso/base_mg996r/`: el código de Onshape de `compartir/Base_MG996R.stl` y 5 vistas.

**No vino** (pídeselo a quien empezó si lo necesitas): la guía del curso en PDF, la carpeta `robot_2` con los STL
originales del MK1, la guía de Onshape, Webots y la cinemática en MATLAB (las piezas que usa el programa ya están en
`dinamica/datos/piezas/`).

---

## 12. Instalar todo (cuando haga falta)

| Para | Necesitas |
|---|---|
| Web, pruebas y simulador | Python 3.9+ y `instalar.bat`/`instalar.command` |
| Laboratorio de dinámica y sus tests | Lo instala `instalar` (numpy, matplotlib). A mano: `.venv/bin/pip install -r dinamica/requirements.txt` |
| Tests del PID y `verificar.py` | Un compilador de C++ (clang++ o g++). `verificar.py` es para Mac/Linux; en Windows, WSL |
| Subir firmware | Arduino IDE, o `arduino-cli` para `eezybot firmware subir --placa nodemcu` (o `d1mini`, `uno`…) |
| ESP8266 | El núcleo esp8266. En el Arduino IDE: Preferencias → URL adicionales `https://arduino.esp8266.com/stable/package_esp8266com_index.json` y después Gestor de placas → esp8266. Con arduino-cli: `arduino-cli core install esp8266:esp8266 --additional-urls https://arduino.esp8266.com/stable/package_esp8266com_index.json` |
| Windows, que aparezca la placa | Driver **CH340** (WCH) o **CP210x** (Silicon Labs), según el chip USB de la placa |
| Recompilar la web o el informe | Node.js 20.19+ o 22.12+ y `npm install` en `interfaz/` o en `dinamica/informe/` |

Probar que todo anda: `.venv/bin/python -m pytest -q` (en Windows, `.venv/Scripts/python -m pytest -q`). Son 149 tests;
sin clang++ ni g++ (lo normal en Windows) pasan 94 y se saltan 55, los del PID: es normal. Ojo: un test de
`tests/test_pid.py` compara `config/calibracion.json` (límites del ANTEBRAZO y codo) con `lab_dinamica.ino` y
`dinamica/lab/pid.py`. Si calibras el antebrazo o el codo, ese test falla hasta que cambies igual esos dos archivos:
no vuelvas atrás la calibración.


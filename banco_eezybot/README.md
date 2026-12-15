# EEZYbot Test Bench · backend

Software de pruebas de funcionamiento para el brazo **EEZYbotARM MK1** (4 servos + Arduino).
Incluye el firmware del Arduino, el driver en Python, un simulador, el banco de pruebas
con reportes, una línea de comandos y una **interfaz web local** que corre en tu Mac (sin internet).

```
App (Python, tu computadora)
 ├─ eezybot/web/            interfaz en el navegador (python -m eezybot web)
 ├─ eezybot/cli.py          línea de comandos
 ├─ eezybot/banco/          9 pruebas + reportes (PASS/FAIL, CSV, JSON, Markdown)
 └─ eezybot/brazo.py        driver ─┬─ conexion.py   puerto serie real
                                    └─ simulador.py  firmware simulado (sin robot)
          ⇅  USB serie 115200, comandos de texto
firmware/eezybot_fw/eezybot_fw.ino   límites · movimiento suave · STOP · watchdog
          ↓
4 servos (+ fuente 5 V externa, 4 a 5 A)
  ESP8266 + PCA9685 (el robot): base canal 0 · brazo 1 · antebrazo 2 · gripper 3
  Uno/Nano (pines directos):    base D5 · brazo D3 · antebrazo D4 · gripper D2
```

> **¿Primera vez?** Lee [INICIO_RAPIDO.md](INICIO_RAPIDO.md): instalar con doble clic (`instalar.command` en Mac,
> `instalar.bat` en Windows) y abrir el banco con `iniciar` o `iniciar-simulador`. Para pasarle
> el proyecto a otra persona: `./empaquetar.sh`.
>
> **¿Te pasaron el proyecto?** Empieza por [PARA_ALEX.md](PARA_ALEX.md) (cómo vamos y qué falta, incluido el PID del
> curso) y responde [PREGUNTAS_PARA_ALEX.md](PREGUNTAS_PARA_ALEX.md).

## 1. Instalar

Lo más simple: doble clic en `instalar.command` (Mac) o `instalar.bat` (Windows). A mano:

```bash
cd BancoEEZYbot          # la carpeta donde descomprimiste el proyecto
python3 -m venv .venv    # en Windows: python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate (cmd) o source .venv/Scripts/activate (Git Bash)
pip install -r requirements.txt -r dinamica/requirements.txt
```

## 2. Cargar el firmware

Revisa primero, al inicio de `firmware/eezybot_fw/eezybot_fw.ino`, los **canales** (`CANALES`, con ESP8266 + PCA9685)
o los **pines** (`PINES`, con Uno/Nano) y los
**pulsos** de tus servos (`PULSO_MIN_US`, `PULSO_MAX_US`). Luego súbelo de una de estas dos formas:

**Desde la app** (necesita arduino-cli; en Mac: `brew install arduino-cli && arduino-cli core install arduino:avr`; para el ESP8266, además el núcleo esp8266, ver más abajo):

```bash
python -m eezybot firmware compilar --placa uno   # solo verificar
python -m eezybot firmware subir --placa uno      # compilar y subir
```

Placas: `uno`, `nano`, `nano-viejo` (clones con bootloader antiguo: prueba esta si `nano` no sube), `mega`,
`nodemcu` y `d1mini` (ESP8266, ver más abajo).
Ya está compilado y verificado para Uno y Nano: usa el 37 % (Uno) o el 39 % (Nano) de la memoria de programa y el 30 % de la RAM.

**Desde el Arduino IDE:** abre el `.ino`, elige la placa y súbelo. En el Monitor Serie (115200 baudios,
"Nueva línea") debe aparecer `READY EEZYBOT-FW 0.4`.

En ambos casos, **cierra el Monitor Serie y la interfaz web** antes de subir o de conectarte: el puerto
solo lo puede usar un programa a la vez.

Conexiones (las del video): servos con fuente externa de 5 V y 4 a 5 A (un MG996R y tres MG90S; 2 A se queda corto),
**tierra común** con el Arduino,
y un capacitor de 470–1000 µF entre 5 V y GND de los servos. No alimentes los servos desde el pin 5V del Arduino.

### Con un ESP8266 (NodeMCU o Wemos D1 mini) por USB

El mismo `.ino` sirve. Con el ESP8266, por defecto los servos se manejan con un **módulo PCA9685** (I2C,
16 canales), no directo desde los pines. La app, las pruebas y la interfaz web funcionan igual que con el Arduino.
**Sin probar todavía:** no se ha compilado con el núcleo esp8266 ni se ha probado en la placa real.

1. Instala el soporte para ESP8266 (una sola vez):
   - **Arduino IDE:** Archivo → Preferencias → *URLs adicionales de gestor de placas*:
     `https://arduino.esp8266.com/stable/package_esp8266com_index.json`. Luego Herramientas → Placa →
     Gestor de placas → instala **esp8266**.
   - **arduino-cli:** `arduino-cli core install esp8266:esp8266 --additional-urls https://arduino.esp8266.com/stable/package_esp8266com_index.json`
2. Sube el firmware: en el IDE elige *NodeMCU 1.0 (ESP-12E Module)* o *LOLIN(WEMOS) D1 R2 & mini*; desde la app:
   `python -m eezybot firmware subir --placa nodemcu` (o `--placa d1mini`). Si no sube, mantén apretado
   el botón **FLASH** al empezar.
3. Cableado con el **PCA9685**:

   | ESP8266 | PCA9685 |
   |---|---|
   | D2 (GPIO4) | SDA |
   | D1 (GPIO5) | SCL |
   | 3V3 | VCC (lógica del módulo) |
   | GND | GND |

   Servos en los canales del módulo: **base 0, brazo 1, antebrazo 2, gripper 3**. Si tu orden es otro, cámbialo
   en la línea `CANALES` del `.ino`. El módulo usa la dirección I2C `0x40` (sin soldar A0–A5); si cambiaste
   los puentes, ajusta `PCA_DIRECCION`.
4. **Alimentación:** los servos se alimentan por la bornera **V+ / GND** del PCA9685 con una fuente externa de
   5 V y 4 a 5 A (2 A se queda corto), con tierra común con el ESP8266. **Nunca** alimentes los servos desde 3V3 o VIN de la placa.
   Si el módulo no trae capacitor grande, pon uno de 470–1000 µF en la bornera.
5. **Sin PCA9685** (servos directo a la placa): pon `#define USAR_PCA9685 0` al inicio del `.ino`. Entonces
   los pines son base D1, brazo D2, antebrazo D5 y gripper D6. No uses D3, D4 ni D8 (si un servo los toca al
   encender, la placa no arranca) ni RX/TX (son el USB).

Al encender, el ESP8266 manda unos caracteres raros por el puerto (su arranque a otra velocidad). Es normal:
la app los ignora y espera `READY EEZYBOT-FW 0.4`. Por ahora la conexión es solo por USB; el WiFi queda pendiente.

## 3. Usar

### Interfaz web (recomendado)

```bash
python -m eezybot web          # con el robot: lo conectas desde la página
python -m eezybot --sim web    # practicar con el simulador
```

Se abre en el navegador, en `http://127.0.0.1:8765`. Está hecha en **React + Tailwind** con estilo de
vidrio «Noche»: placas de vidrio con canto de luz sobre una mesa con lámpara (claras de día, negras de noche), letra **Atkinson Hyperlegible Next** guardada en el proyecto (funciona sin internet),
botones como teclas de teclado (la opción elegida queda hundida), animaciones con **Motion** y ayudas emergentes de **Radix** en lugar de párrafos fijos.

Sin robot conectado se ve una **luz testigo**. Mientras no hay Arduino está apagada y la página vuelve a mirar el USB sola
cada 3 segundos, así que basta con enchufar el cable. Cuando lo encuentra se enciende y queda una sola tecla para conectar.
Si quieres usar otro puerto, está en «Otro puerto…», y el simulador está al lado, en su placa chica.

Una vez conectado, la página tiene cuatro secciones:

- **Control:** el robot arriba (en **3D** o en **Plano**), sus datos a la derecha y los mandos abajo, en fila, como en el
  pupitre de un robot industrial:
  - tres diales (base, brazo y antebrazo; *Rotary Dial* de 21st.dev) que mueven el brazo en vivo. Las marcas apagadas son
    ángulos que ahora no se pueden alcanzar porque las piezas chocarían: en el tope, el dial dice qué mover primero;
  - un círculo que se toca para abrir o cerrar la pinza (su dibujo se mueve con la de verdad), y el botón *Ir a reposo*;
  - un solo selector de movimiento: **Suave**, **Normal** o **Rápido** (fija la velocidad y la aceleración).

  A la derecha están la respuesta del robot, el % de pruebas aprobadas, el tiempo conectado y la telemetría de los
  últimos 30 s: una tira por articulación, con su objetivo punteado. Señala un momento de la gráfica para leer los ángulos de ese instante. El **PARO** es la tecla roja y está siempre en la esquina de abajo: a la izquierda en la computadora, a la derecha en el celular.
- **Pruebas:** línea de tiempo de las 9 pruebas. Pasa el mouse sobre una prueba para ver qué hace. Cuando una
  prueba necesita tus ojos, aparece una franja ámbar arriba con la pregunta.
- **Calibración:** una tarjeta por articulación con su rango dibujado y *Probar* para ir lento a un ángulo.
- **Consola:** un monitor serie. Arriba escribes una orden; en la pantalla ves todo lo que va y viene del Arduino (los
  errores en rojo y los avisos en ámbar); al costado eliges qué ver (lo enviado, las respuestas, los errores o los avisos)
  y debajo hay atajos que mandan una orden con un toque. Si subes a leer, la pantalla se queda quieta hasta que vuelves al final.

Atajos de teclado:

- **⌘K** (Ctrl+K en Windows) abre la paleta de comandos. Escribe "abrir gripper", "vista lateral", "home"…
- **Esc** es la parada de emergencia: suelta los servos al instante, incluso en medio de una corrida.

El botón de luna y sol (abajo en la barra lateral) cambia entre tema claro y oscuro. Mientras la página está conectada, el firmware tiene el
watchdog activo: si el servidor o la computadora se cuelgan, el brazo se suelta solo a los 2 segundos.

Cada articulación tiene su color en los diales, la gráfica y el 3D: azul la base, naranja el brazo, verde el
antebrazo y amarillo el gripper.

### Línea de comandos

Todo funciona igual con el robot o con el simulador (`--sim`):

```bash
python -m eezybot puertos                    # ver puertos y el Arduino detectado
python -m eezybot --sim ping                 # probar sin robot
python -m eezybot estado
python -m eezybot mover BASE 120 --ms 800
python -m eezybot gripper abrir
python -m eezybot home
python -m eezybot consola                    # escribir comandos del protocolo a mano (también: donde, ir X Y Z)
python -m eezybot donde                      # dónde está la pinza: X, Y, Z en mm
python -m eezybot donde 90 90 150            # dónde quedaría con esos ángulos (sin conectar)
python -m eezybot ir 150 0 100               # llevar la pinza a ese punto (pregunta antes de mover el robot real)
python -m eezybot ir 150 0 100 --calcular    # solo mostrar los ángulos
python -m eezybot pruebas                    # banco completo, te pregunta lo que hay que ver
python -m eezybot pruebas --lista
python -m eezybot pruebas --solo conexion,limites,parada
python -m eezybot --sim --sim-escala 20 pruebas --auto   # simulador 20 veces más rápido
```

Opciones útiles: `--puerto /dev/cu.usbmodem1101`, `-v` (muestra cada línea enviada y recibida),
`--resistencia-min 5`, `--gripper-ciclos 10`.

> Un Uno o Nano se **reinicia cada vez que se abre el puerto**, así que cada orden suelta
> (`mover`, `home`…) arranca desde home. Para varias órdenes seguidas usa `consola` o el banco.

Las coordenadas de `donde` e `ir` están en milímetros, con el origen en la mesa justo debajo del eje de la base:
**X** hacia el frente del robot, **Y** hacia su izquierda (negativo: a su derecha) y **Z** la altura sobre la mesa.
El punto es el de agarre, entre los dedos y 10 mm antes de la punta. Si el punto no se alcanza sin salirse de los
límites (o del límite del codo), `ir` lo dice y no mueve nada. Las medidas salen de las piezas STL, salvo la altura
de la base, que está estimada de las fotos del 5 dic 2026 (63 mm, ±3 mm; `plato_sobre_mesa` en `eezybot/cinematica.py`): conviene medirla.

## 4. Calibrar

`config/calibracion.json` trae valores iniciales. Ajústalos a tu brazo:

1. En la página **Calibración**, mueve cada articulación en pasos chicos con *Probar*.
2. Anota hasta dónde llega **sin trabarse ni zumbar**: ese es su `min` y su `max`.
3. Elige una posición de reposo cómoda (`home`).
4. Ajusta las poses de `secuencia_pick_place` a tu mesa.

Al conectarse, la app envía estos límites al firmware y desde ese momento el Arduino rechaza cualquier ángulo fuera de rango,
aunque la orden venga de otro programa.

### El límite del codo

Hay poses en las que cada ángulo por separado está permitido, pero juntos hacen chocar las piezas (por ejemplo, la pinza
contra la base). Por eso existe `codo`: **antebrazo más brazo** debe quedar entre su `min` y su `max` (210 y 327). Es la suma (desde el
firmware 0.4) porque en el robot real los dos servos del hombro giran en sentidos opuestos; antes era la resta. El
firmware rechaza las poses que no lo cumplen y, con los diales, el brazo frena antes de llegar.

Esos números salen de las piezas 3D, de la base estimada y de lo visto el 9 dic en el robot real (con 100 y 100 la pinza
llegaba al suelo), no de una medición. Al calibrar, acércate
despacio a esas poses: si algo roza antes, sube `min` o baja `max`.

### Hacia dónde gira cada servo (antes de usar `ir` o de confiar en el límite del codo)

Los servos del brazo y del antebrazo van en el mismo eje, uno frente al otro, y el firmware no invierte ninguno: puede que
uno de los dos gire al revés de lo que supone el software. Compruébalo una vez, en pasos chicos (con *Probar* o `consola`):

1. Lleva **BRAZO** de 90 a 100: el software dice que el brazo se **inclina hacia adelante** (visto el 9 dic).
2. Lleva **ANTEBRAZO** de 150 a 160: el software dice que la **pinza sube**. Mide también, con escuadra, con qué ángulo
   el antebrazo queda horizontal (`antebrazo_horizontal`, hoy 175 estimado).
3. Si alguno va al revés, pon su sentido en `-1` en `eezybot/cinematica.py` (`sentido_brazo` o `sentido_antebrazo`) y en
   `interfaz/src/tres/brazo.ts` y `interfaz/src/componentes/VistaPlano.tsx` (`SENTIDO_BRAZO` o `SENTIDO_ANTEBRAZO`), y
   corre `npm run build` en `interfaz/`. Un test avisa si no quedaron iguales.

Hoy quedan distintos (BRAZO −1, ANTEBRAZO 1), y por eso el límite del codo es la suma. Si al medir quedaran iguales, el
codo vuelve a ser la resta: hay que cambiarlo a la vez en el firmware, el simulador, `eezybot/config.py`,
`interfaz/src/banco.ts`, `lab_dinamica.ino` y `dinamica/lab/pid.py`.

## 5. Las pruebas

| ID | Prueba | Cómo decide |
|---|---|---|
| `conexion` | Conexión | 5 PING; latencia máxima ≤ `latencia_max_ms` |
| `limites` | Límites de seguridad | El firmware tiene los límites de la calibración, rechaza min−1 y max+1, y rechaza las poses fuera del límite del codo |
| `watchdog` | Watchdog | Si la PC deja de hablar 500 ms, llega `EVT WATCHDOG` y los servos se sueltan |
| `parada` | Parada de emergencia | STOP a mitad de un giro: frena entre origen y destino, no se mueve más, bloquea hasta ENABLE |
| `recorrido` | Recorrido | Cada articulación va a min → max → home; la persona confirma que no se trabó |
| `gripper` | Ciclos del gripper | N ciclos abrir/cerrar; la persona confirma |
| `pick_place` | Pick & place | Ejecuta la secuencia; la persona confirma que el objeto llegó a B |
| `repetibilidad` | Repetibilidad | Vuelve N veces a la misma pose; la persona mide el desvío en papel milimetrado |
| `resistencia` | Resistencia | Repite la secuencia por minutos; falla si el Arduino se reinicia o hay errores |

Los servos de hobby **no informan si llegaron**: el firmware reporta la posición que mandó. Por eso varias pruebas
preguntan a la persona. Con `--auto` esas preguntas se saltan y el reporte dice "sin confirmación visual".

Cada corrida se guarda en `reportes/<fecha_hora>/`:
`reporte.md` (para entregar), `resultados.csv`, `resultados.json` y `protocolo.log` (todo lo enviado y recibido).

**Agregar una prueba:** escribe una función en `eezybot/banco/pruebas.py` y súmala a la lista `PRUEBAS`.

## 6. Protocolo

Una orden por línea, respuesta en una línea. Mayúsculas o minúsculas da igual.

| Orden | Respuesta |
|---|---|
| `PING` | `PONG` |
| `INFO` | `OK EEZYBOT-FW 0.4 J=4` |
| `STATUS` | `POS <base> <brazo> <antebrazo> <gripper> MOV 0/1 STOP 0/1` |
| `MOVE <ART> <grados> [ms]` | `OK` |
| `MOVEALL <b> <br> <ab> <g> [ms]` | `OK` (todas terminan juntas) |
| `GRIP OPEN\|CLOSE [ms]` | `OK` (abre al `max` del gripper, cierra al `min`) |
| `HOME [ms]` | `OK` |
| `TRACK <b> <br> <ab> <g>` | `OK` (seguimiento suave: persigue la pose con aceleración limitada; se puede reenviar muchas veces por segundo) |
| `SPEED <grados/s>` | `OK` (velocidad máxima sin ms y del seguimiento) |
| `ACCEL <grados/s²>` | `OK` (aceleración del seguimiento, por defecto 240) |
| `LIMITS <ART>` | `LIM <ART> <min> <max> <home>` |
| `LIMITS <ART> <min> <max> [home]` | `OK` |
| `LIMITS CODO` | `LIM CODO <min> <max>` (antebrazo menos brazo) |
| `LIMITS CODO <min> <max>` | `OK` |
| `WATCHDOG <ms>` | `OK` (0 = apagado) |
| `STOP` | `OK STOP` (suelta todos los servos) |
| `ENABLE` | `OK` (activa los servos: la placa arranca con ellos sueltos, `STOP 1`, y cada uno va a su HOME) |
| `SENSORS` | `SENS <base> <brazo> <antebrazo>`: voltaje de los potenciómetros en mV, leído por el ADS1115 (-1 si esa lectura falló). Mide también con los servos sueltos tras `STOP`. Sin ADS1115: `ERR NOSENSOR` |
| `CAL <ART> <mV1> <g1> <mV2> <g2>` | `OK`: calibración del sensor de `BASE`, `BRAZO` o `ANTEBRAZO` con dos puntos (ángulo real en la escala de los diales). `CAL <ART>` la consulta (`CAL BASE NO` si no hay) |
| `PID <ART> <kp> <ki> <kd>` | `OK`: enciende el PID externo de esa articulación (Kp y Ki de 0 a 5, Kd de 0 a 0.5, con punto decimal). `ERR NOCAL` sin calibrar, `ERR SENSOR <ART> <mV>` si la lectura es imposible |
| `PID <ART> OFF` · `PID OFF` | `OK`: apaga una o las tres |
| `PIDSTAT` | `PIDS <encendidos> <3 referencias> <3 medidos o NA> <3 órdenes al servo>`, por ejemplo `PIDS 100 90.0 90.0 150.0 88.2 NA NA 91.6 90.0 150.0` |

`<ART>` es `BASE`, `BRAZO`, `ANTEBRAZO`, `GRIPPER` o su número (0–3).
Errores: `ERR CMD`, `ERR ARGS`, `ERR ART`, `ERR LIMIT <ART> <min> <max>`, `ERR LIMIT CODO <min> <max>`, `ERR STOPPED`, `ERR RANGO`, `ERR LINEA_LARGA`, `ERR NOSENSOR`, `ERR NOCAL`, `ERR SENSOR <ART> <mV>`.
Mensajes que llegan solos: `READY EEZYBOT-FW 0.4` (el Arduino arrancó), `EVT WATCHDOG` y `EVT SENSOR <ART> <mV>` (con el PID encendido, el sensor dio una lectura imposible: soltó los servos y apagó los tres PID).

**PID externo (firmware 0.3).** Cada 20 ms, en cada articulación con el PID encendido: `orden = referencia + kp·error + ki·integral + kd·derivada` (error = referencia − medido; la derivada es la de lo medido, filtrada). La referencia es la de siempre (`MOVE`, `TRACK`, `HOME`…): el PID solo corrige lo que recibe el servo, que conserva su control interno. La corrección no pasa de ±15°, la integral de ±5 °·s, y la orden no sale de los límites ni del codo. Es lectura imposible: sin respuesta, pegada a 0 o a 4096 mV, a más de 20° fuera de los límites, a más de 40° de la referencia o un salto de más de 15° en 20 ms. Tras encender los servos (`ENABLE`) espera 300 ms antes de corregir. `STOP` y el watchdog apagan los tres PID.

Si cambias el firmware, cambia igual `eezybot/simulador.py` para que el simulador siga diciendo la verdad.

## 7. Desarrollo

```bash
python -m pytest -q        # 149 tests, ~25 s (los de dinamica/ y 2 de cinemática piden dinamica/requirements.txt; los del PID, también clang++ o g++)
```

### Modificar la interfaz

El código de la interfaz está en `interfaz/` (React 19, TypeScript, Vite y Tailwind 4). `python -m eezybot web`
sirve la versión **ya compilada** de `eezybot/web/app/`, así que para *usar* el banco no hace falta Node.
Para *cambiar* la interfaz sí lo necesitas:

```bash
cd interfaz
npm install           # una sola vez
npm run dev           # http://localhost:5173 con recarga instantánea (deja corriendo python -m eezybot --sim web)
npm run build         # compila a eezybot/web/app/
```

- `src/banco.ts`: el estado compartido y la conexión en vivo con el servidor Python (EventSource).
- `src/paginas/`: Control, Pruebas, Calibración y Consola.
- `src/tres/`: la maqueta 3D (Three.js), armada con las piezas reales del MK1. En `brazo.ts` se ajustan las medidas de
  la base (`BASE_REAL`: dos discos de 160 mm con 4 columnas y un plato giratorio de 100 mm, estimados de las fotos del 5 dic 2026) y, si tu brazo se ve girado distinto, los ángulos
  `BASE_AL_FRENTE`, `BRAZO_VERTICAL` y `ANTEBRAZO_HORIZONTAL`. `escena.ts` tiene la mesa, las luces y la cámara.
- `npm run piezas`: vuelve a generar `src/tres/piezas.bin` desde los STL de `dinamica/datos/piezas/`. Solo hace falta si
  cambian esas piezas.
- `src/components/ui/ui-dial.tsx` y `src/lib/lumesec/`: el *Rotary Dial* de 21st.dev (LumeSec Elements, licencia MIT),
  adaptado con color por articulación, sufijo de grados, estado desactivado y el tramo alcanzable (`from` y `to`).

Si borras `eezybot/web/app/`, el servidor vuelve a la interfaz clásica de `eezybot/web/estaticos/`, que no usa React.

## Pendiente

La lista completa está en [PARA_ALEX.md](PARA_ALEX.md).

- **PID del antebrazo** (lo exige el curso): hecho y probado solo en simulación, para Arduino UNO
  (`firmware/lab_dinamica/`). Falta decidir la placa, pasarlo al ESP8266 + PCA9685 si es esa, y montar el sensor
  (potenciómetro interno del servo con 220 kΩ a A0; ver [dinamica/README.md](dinamica/README.md) y
  `dinamica/guia_potenciometro/`).
- Probar con el ESP8266 y el brazo reales, y calibrar.
- Medir la base con regla y comprobar el sentido de giro de los servos.
- Sensor de corriente INA219 para detectar servos trabados sin depender de la vista.
- Conexión por WiFi del ESP8266.

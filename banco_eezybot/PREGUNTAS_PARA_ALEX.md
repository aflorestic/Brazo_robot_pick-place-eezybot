# Preguntas para Alex

Lo que no sabemos y solo puedes responder tú (o quien tenga el robot en la mano). Escribe la respuesta debajo de cada
pregunta, aunque sea "no sé". Las de la parte A son las más urgentes: deciden qué se programa después.

Si una respuesta está vacía y el trabajo depende de ella, pregúntasela a Alex y no la
supongas. Cuando responda, anota la respuesta aquí y haz el cambio que indica "Qué cambia". Nunca muevas el robot real sin decirle antes qué se va a mover.

---

## A. Lo urgente

**A1. ¿Qué placa tienen exactamente?** NodeMCU (¿su chip USB dice CP2102 o CH340?), Wemos D1 mini, un módulo ESP-12
suelto o un Arduino Uno. Si puedes, saca una foto donde se lea lo impreso.
- Por qué: define con qué opción se sube el firmware, qué driver necesita Windows y si el sensor del PID con la
  resistencia de 220 kΩ es seguro (solo en NodeMCU o D1 mini; en un ESP-12 suelto se quema A0).
- Qué cambia: `--placa nodemcu|d1mini|uno` al subir; el circuito del sensor; el firmware del PID.
- Respuesta (9 dic 2026, según el documento «Contexto_brazo_robotico» que mandó Alex): ESP8266 NodeMCU 1.0 (ESP-12E), en COM3 de Windows. El chip USB no se dijo.

**A2. ¿Con qué placa van a hacer el PID?** ¿Con el ESP8266 del robot (hay que pasar el PID a esa placa) o pueden
conseguir un Arduino UNO (el firmware del PID ya está hecho para el UNO, probado solo en simulación)?
- Por qué: es el trabajo que sigue y lo pide el curso. Quedó sin respuesta el 5 dic. Ver `PARA_ALEX.md`, sección 5.
- Qué cambia: con el ESP8266, portar `firmware/lab_dinamica/` y `dinamica/lab/`; con el UNO, pasar los cables de señal
  de los servos a sus pines. En los dos casos hay que adaptar el Python del laboratorio (`dinamica/lab/`) a un solo
  sensor, porque hoy `calibrar` exige dos (o montar también el sensor del brazo, solo posible con el UNO).
- Respuesta (9 dic 2026): con el ESP8266. Las tres articulaciones (base, brazo, antebrazo) se miden con un ADS1115 (I2C 0x48, mismo bus que el PCA9685; ADDR a GND; VDD a 3V3) en A0, A1 y A2. La pinza queda fuera. El PID va afuera, sin tocar el control interno de los servos. Queda descartado el camino del UNO y de los 220 kΩ a A0.

**A3. ¿Cuál es la fecha de entrega y qué hay que entregar?** ¿Informe Word, video, demostración en vivo? ¿El PID va en
el mismo informe del Lab 01 o es otro informe?
- Por qué: no aparece en ninguna conversación ("estamos sobre el tiempo"). Con la fecha se decide si conviene el UNO.
- Qué cambia: la portada y una sección nueva del PID en `dinamica/informe/generar_informe.js`.
- Respuesta (9 dic 2026, informe técnico de Alex): la exposición es el **11 de diciembre de 2026**. Se pide un **informe nuevo**. Para la expo: interfaz web y firmware.

**A4. ¿Qué tiene que mostrar el PID al profesor?** ¿Un escalón (por ejemplo, el antebrazo de 120° a 150°), seguir una
trayectoria, sostener un peso, la comparación con y sin PID? ¿Pide algún método de sintonía?
- Por qué: hoy el PID actúa durante una trayectoria (`TRAY`) y el ajuste simulado compara un escalón de 120° a 150°
  con 20 g.
- Qué cambia: `dinamica/lab/pid.py` (INTENTOS, INICIO, FINAL, CARGA_G), `dinamica/lab/capturar.py` y el firmware.
- Respuesta (9 dic 2026, informe técnico de Alex): el profesor **no acepta el PID solo en una articulación**: van **base, brazo y antebrazo**. Pide textual: "control angular, y gráficas y además regula la posición o velocidad de cada articulación de forma precisa y estable, y además también diferencia control de PID y sin PID". En la web quieren elegir la articulación, la referencia, Kp/Ki/Kd y la tolerancia de cada una, encender y apagar el PID, ver ángulo, voltaje, error y señal de control en vivo, comparar con y sin PID (MAE, RMSE, error máximo, error final, tiempo de establecimiento, sobreimpulso) y exportar CSV.

**A5. ¿Los servos van a un módulo PCA9685? ¿En qué canal está cada uno?** (base, brazo, antebrazo, pinza). ¿Soldaron
algún puente de dirección en el módulo? ¿SDA va a D2, SCL a D1 y VCC a 3V3?
- Por qué: si el orden está mal, cada orden mueve otro servo y el límite del codo protege al servo equivocado.
- Qué cambia: `CANALES`, `PCA_DIRECCION` y `USAR_PCA9685` en `firmware/eezybot_fw/eezybot_fw.ino`.
- Hoy se supone: PCA9685 en 0x40, canales base 0, brazo 1, antebrazo 2, pinza 3.
- Respuesta (9 dic 2026): sí, PCA9685 en 0x40, canales base 0, brazo 1, antebrazo 2 (como se suponía); la pinza no está en el alcance actual. SDA a D2, SCL a D1, VCC a 3V3. Sus programas de prueba usan pulsos 154–460 de 4096 a 50 Hz (unos 750–2250 µs), sin calibrar.

**A6. ¿De cuántos amperes es la fuente de los servos y en qué voltaje la dejan?** ¿Tiene un capacitor de 470 a
1000 µF? ¿La tierra está unida con la de la placa?
- Por qué: con un MG996R y tres MG90S se recomiendan 4 a 5 A a 5 V. Con menos, la placa se reinicia y los servos
  tiemblan. Y el voltaje importa para el sensor del PID: el potenciómetro se alimenta del servo, así que con más de
  5 V la entrada analógica de la placa puede recibir de más. Quien empezó dijo que la fuente "se puede regular".
- Qué cambia: el paso 1 de «Primera vez con el robot» en `INICIO_RAPIDO.md` y los documentos.
- Respuesta (9 dic 2026, informe técnico de Alex): fuente de 5 V, corriente máxima desconocida, sin capacitor externo (en las fotos el PCA9685 trae uno soldado), tierra común entre módulos: sí.

**A7. ¿Quién tiene el robot y la placa? ¿Eres del mismo grupo? ¿Cómo se ubica a quien empezó si hace falta preguntarle
algo? ¿Quién es «el ING» que podría soldar el sensor?**
- Por qué: sin eso no se puede planear la primera prueba con el robot ni saber a quién preguntarle las partes B a E.
- Respuesta:

**A8. ¿El Lab 01 ya se entregó (con la sesión 3 simulada)? ¿El PID va en un informe nuevo o en el mismo?** ¿Hay que
rehacer la sesión 3 con mediciones reales? Con el ESP8266 hay una sola entrada analógica: medir dos articulaciones
pediría un UNO o un conversor analógico externo (ADS1115).
- Por qué: si el Lab 01 ya se entregó, no tiene sentido ponerlo al día (sección 6 de `PARA_ALEX.md`) ni las preguntas
  F2 a F4.
- Respuesta (9 dic 2026, informe técnico de Alex): el Lab 01 ya se entregó. El PID va en un informe nuevo.

---

## B. Servos y montaje

**B1. ¿Qué servo es cada uno?** ¿La base es un MG996R? ¿Brazo y antebrazo, MG90S? ¿La pinza es MG90S o el SG90 azul
que se ve en las fotos? ¿Los dos del hombro ya son los MG90S negros?
- Qué cambia: la maqueta 3D (`interfaz/src/tres/brazo.ts`), los datos del servo en `dinamica/datos/parametros.json`
  (hoy SG90) y quizá el rango de pulsos.
- Respuesta:

**B2. ¿Dónde y cómo va el servo de la base (MG996R)?** ¿Entre los dos discos? ¿El plato que gira va atornillado directo
a su brazo de plástico o hay engranajes?
- Por qué: no se ve en ninguna foto, así que la maqueta no lo dibuja. Si hay engranajes, 1 grado del servo ya no es
  1 grado de la base.
- Respuesta:

**B3. ¿Usaron la pieza `compartir/Base_MG996R.stl`?** (la base del MK1 agrandada para el MG996R, de unos 95 × 91 ×
45 mm, con forma de trébol). ¿Está escondida dentro de la base o quedó descartada?
- Respuesta:

**B4. ¿Existen archivos (STL, Tinkercad, Fusion, Onshape) de los discos, las columnas y el plato que gira?**
- Por qué: con ellos no habría que estimar las medidas de la base.
- Respuesta:

**B5. Mirando el robot de frente, ¿el servo del BRAZO está a su derecha o a su izquierda?** (El otro servo del hombro
es el del ANTEBRAZO. Solo para la maqueta.)
- Respuesta:

---

## C. Medidas con regla

**C1. Medidas de la base:** altura de la mesa a la cara del plato donde apoya la torre (la más importante),
diámetro y grosor de los discos, altura de la mesa al disco de arriba, diámetro y alto del plato.
- Hoy se supone: torre a 63 mm de la mesa, discos de 160 mm y 8 mm, disco de arriba a 47 mm, plato de 100 × 18 mm.
- Qué cambia: `BASE_REAL` en `interfaz/src/tres/brazo.ts` y `plato_sobre_mesa` en `eezybot/cinematica.py` (un test
  exige que coincidan). Después `npm run build` en `interfaz/`.
- Respuesta:

**C2. Con el robot en HOME (BASE 90, BRAZO 90, ANTEBRAZO 150), ¿dónde queda la pinza?** El punto es el que está entre
los dedos, a media altura y 10 mm antes de la punta. Mide cuánto queda hacia adelante (X) y hacia el costado (Y) desde
el centro del plato que gira, y de alto (Z) desde la mesa.
- Hoy se calcula: X 131,6 mm, Y −1,9 mm, Z 153,8 mm. Si da muy distinto, algo de lo supuesto está mal.
- Respuesta:

**C3. ¿Cuánto pesa cada pieza impresa y cada servo?** (balanza de 0,1 g). ¿Cuánto hay entre los dos agujeros de los
extremos de la pieza 004 (el brazo) y de la 005 (el antebrazo)? Sirve para confirmar los largos del modelo.
- Qué cambia: `masas_medidas_g` en `dinamica/datos/parametros.json` (hoy todo `null`) y el informe.
- Respuesta:

---

## D. En el robot, cuando lo prueben (pasos chicos, con la mano cerca del corte de la fuente)

**D1. Al llevar BRAZO de 90 a 100, ¿el brazo se inclina hacia atrás? Al llevar ANTEBRAZO de 150 a 160, ¿la pinza
sube?**
- Si alguno va al revés: `sentido_brazo`/`sentido_antebrazo` en `eezybot/cinematica.py` y `SENTIDO_*` en
  `interfaz/src/tres/brazo.ts` y `interfaz/src/componentes/VistaPlano.tsx` a -1 (ver paso 4 de `INICIO_RAPIDO.md`).
- Respuesta:

**D2. Con BASE en 90, ¿la pinza mira justo al frente? Al subir BASE (por ejemplo a 100), ¿el brazo gira hacia su
izquierda (contra las agujas del reloj, visto desde arriba)?**
- Si no: hay que agregar una constante de sentido para la base (hoy no existe).
- Respuesta:

**D3. Con BRAZO en 90, ¿el brazo queda vertical? Con ANTEBRAZO en 150, ¿el antebrazo queda paralelo a la mesa?**
- Qué cambia: `brazo_vertical`/`antebrazo_horizontal` en `cinematica.py`, sus copias en `brazo.ts` y, en
  `VistaPlano.tsx`, `ANTEBRAZO_HORIZONTAL` y el 90 del brazo escrito a mano en dos lugares (ningún test lo revisa).
- Respuesta:

**D4. ¿Hasta dónde llega cada articulación sin trabarse ni zumbar?** (mínimo, máximo y una posición de reposo cómoda.)
Se busca en la pestaña Calibración con *Probar*.
- Hoy: BASE 0-180 (90), BRAZO 30-140 (90), ANTEBRAZO 80-180 (150), GRIPPER (pinza) 0-60 (0).
- Respuesta (9 dic 2026, informe técnico de Alex): límites físicos en ángulos de Alex, **no en grados de servo** (falta saber a qué orden corresponde cada cero): base de 90° a 180°, brazo de 0° a 100°, antebrazo de 0° a 80°. No se sabe cómo midió los ángulos.

**D5. ¿Con qué diferencia ANTEBRAZO − BRAZO empiezan a chocar las piezas o la pinza toca la base?**
- Hoy: entre 10 y 122. Se cambia en `config/calibracion.json` y en los valores por defecto del firmware, el simulador,
  `config.py`, `lab_dinamica.ino`, `dinamica/lab/pid.py` y los textos esperados de `tests/test_pid.py` (deben quedar
  iguales).
- Respuesta (9 dic 2026, informe técnico de Alex): posiciones críticas en sus ángulos: brazo 90° y antebrazo 40°, choque entre brazo y antebrazo; brazo 0° y antebrazo 65°, la pinza toca el piso; brazo 90° y antebrazo 0°, pinza arriba. No hay mapa completo ni márgenes.

**D6. En la pinza, ¿qué ángulo la cierra y cuál la abre? ¿Cerrar aprieta sin forzar el servo?**
- Hoy: 0 = cerrada, 60 = abierta.
- Respuesta:

**D7. ¿El MG996R de la base llega a 0° y 180° sin zumbar?** (pulsos de 500 a 2400 µs, iguales para los 4 servos.)
- Respuesta:

---

## E. El sensor del PID

**E1. ¿Ya soldaron el cable a la pata del medio del potenciómetro del servo del antebrazo? ¿Tienen la resistencia de
220 kΩ (sirve de 180 a 270 kΩ)? ¿O prefieren el plan B (un potenciómetro B10K en el codo)?**
- Respuesta: quedó atrás (9 dic 2026): los potenciómetros de los tres servos ya van al ADS1115 (ver A2), sin la
  resistencia de 220 kΩ. Lo que falta saber del cableado está en H1 y H2.

**E2. ¿Quién va a abrir y soldar el servo? ¿Tienen multímetro, cable delgado y un MG90S de repuesto?**
- Respuesta:

---

## F. El informe y el curso

F2 a F4 solo importan si el informe del Lab 01 sigue abierto (pregunta A8).

**F1. ¿Tienes la guía del curso en PDF ("guia robotica.pdf")?** Si sí, ponla en la carpeta del proyecto.
- Respuesta:

**F2. ¿Está bien la portada ("Lab 01", fecha "2 de septiembre de 2026")?**
- Respuesta:

**F3. ¿Pasamos las gráficas a blanco y negro?** (según la guía del curso, si la tienes)
- Respuesta:

**F4. ¿Agregamos las 4 figuras que faltan según la guía del curso?** Las dos condiciones de la Actividad 6, el error
de las 4 condiciones, el diagrama de conexiones y la recta de calibración.
- Respuesta:

**F5. ¿Cuánto peso tiene que levantar el robot y qué error de posición se acepta?** (hoy se supone 0 y 20 g.)
- Respuesta:

---

## G. Tu computadora

**G1. ¿Usas Windows, Mac o Linux?**
- Por qué: los scripts de doble clic cambian (`.bat` o `.command`), en Windows hace falta el driver de la placa y
  `verificar.py` no corre en Windows. Los tests del PID necesitan un compilador de C++: sin él pasan 94 de 149 y se
  saltan 55, y es normal.
- Respuesta (9 dic 2026): Alex usa Windows (puerto COM3) y es quien tiene el robot; la persona que trabaja este proyecto en la Mac le pasa los mensajes. La expo se hace con la compu de Alex, en Windows.

**G2. ¿Tienes instalado el Arduino IDE o arduino-cli? ¿Ya tiene el soporte para ESP8266?**
- Respuesta:

---

## H. Lo nuevo del 9 dic 2026 (sensores por el ADS1115 y PID en el ESP8266)

El firmware del banco ya lee el ADS1115 (`SENSORS`) y el del laboratorio tiene el PID del antebrazo funcionando con el
ESP8266, el PCA9685 y el ADS1115. Todo probado solo en la computadora: para seguir hace falta esto.

**H1. ¿Qué pasó con los sensores del brazo (A1) y del antebrazo (A2)?** En la primera medición casi no cambiaban
(0,1 a 0,16 V en 90°). Con los servos sueltos, ¿cambian al girar el brazo y el antebrazo a mano? ¿El cable del medio de
cada potenciómetro va a la entrada correcta del ADS1115?
- Por qué: sin esos dos sensores no hay PID ni calibración del laboratorio. Es lo que más frena.
- Respuesta (9 dic 2026, informe técnico de Alex): **A1 y A2 están cruzados**: con los servos sin pulsos y la fuente encendida, A2 cambia al mover el brazo (2,778 V en 0°, 2,083 V en 45°, 1,519 V en 90°: unos -14 mV por grado) y A1 al mover el antebrazo (2,694 V en 0°, 2,121 V en 45°, 1,504 V en 80°: unos -15 mV por grado). Por eso en el barrido "casi no cambiaban": se miraba la entrada equivocada. Falta confirmarlo siguiendo los cables. La base (A0) da 1,0 a 1,9 V con pulsos (barrido de 45 a 135, unos 10,2 mV por grado) pero **~0,09 V sin pulsos**: probablemente el MG996R solo alimenta su potenciómetro cuando recibe pulso (no confirmado).
- Medición del 9 dic 2026, noche (Alex, con su programa y el Monitor Serie; datos en `traspaso/mediciones/sensores_2026-12-09.csv`): **los dos sensores funcionan y el cruce está confirmado**. Al mover el antebrazo de 120 a 180 solo cambia A1 (de 1654 a 2747 mV: recta de +17,8 mV/°, R² 0,997, peor punto a 1,6°); al mover el brazo de 0 a 90 solo cambia A2 (de 2728 a 1522 mV: −13,9 mV/°, R² 0,994; sin el punto de 90, −14,8 mV/° y R² 0,999), y A1 se queda quieto (1940 a 1953 mV). Los ángulos son de transportador, moviendo a mano sin pulsos (H6), con el 0 de Alex (H7), no en la escala de la web. Con el brazo en 90, A2 fue de 1522 a 1934 mV: es de colocarlo a mano.
- Medición del 9 dic 2026, 23 h (Alex, datos en `traspaso/mediciones/sensores_2026-12-09_noche.csv`): **Alex cambió los cables del ADS1115**: el cruce era real (antes cada sensor reaccionaba como el de la otra articulación) y ahora el brazo va en A1 y el antebrazo en A2. Al mover el antebrazo de 125 a 180 su voltaje va de 1740 a 2601 mV (+15,9 mV/°, R² 0,998, peor punto a 1,8°) y el del brazo se queda entre 1470 y 1601 mV; al mover el brazo de 0 a 90 su voltaje va de 2739 a 1521 mV (−13,9 mV/°, R² 0,993, peor punto a 4,2°) y el del antebrazo se queda en ~2620 mV, salvo con el brazo en 0, que bajó a 2004 mV (¿se movió el antebrazo?). El firmware pasó a `SENSOR_CANALES = {0, 1, 2}` y el simulador usa estas rectas.

**H2. ¿Cuál es el voltaje más alto que llega a cada entrada del ADS1115?** Con el multímetro, entre el cable del
sensor y GND, moviendo cada articulación de punta a punta.
- Por qué: el ADS1115 va a 3,3 V y ninguna entrada puede pasar de 3,3 V (los potenciómetros se alimentan del servo, a
  5 V). La base daba de 0,57 a 2,4 V; falta saberlo de las otras dos.
- Respuesta (9 dic 2026, informe técnico de Alex): no tiene multímetro. Lo más alto que leyó el ADS1115 con la fuente encendida fue 2,78 V (brazo en 0°); por las rectas medidas, dentro de los límites físicos ninguna entrada debería pasar de unos 2,8 V.

**H3. ¿Hay algo conectado al canal 3 del PCA9685?**
- Por qué: los dos firmwares del proyecto mandan la pinza al canal 3 (a 0° al encender). Si ahí hay otro servo, se
  movería sin querer.
- Respuesta (9 dic 2026, informe técnico de Alex): en el canal 3 va la pinza (Alex dice MG90S; en las fotos se ve un SG90 azul). Sin sensor.

**H4. ¿Los pulsos 154 a 460 de sus programas los probaron en el brazo o venían en el ejemplo?** ¿Algún servo zumba o
choca si se le pide más?
- Por qué: los firmwares del proyecto usan 500 a 2400 µs (102 a 492 de 4096), un rango más ancho que el suyo: con
  ángulos cerca de 0 o de 180, los servos irían más lejos que con sus programas. Complementa D4 y D7.
- Respuesta (9 dic 2026, informe técnico de Alex): no probó el rango completo 154 a 460; antes usó 150 a 600. Ningún rango está validado: hay que verlo por servo.

**H6. En la medición del 9 dic a la noche, ¿los servos estaban con pulsos (sosteniendo) o los movías a mano?** Y con
el brazo en 90, ¿el brazo se movía cuando movías el antebrazo?
- Por qué: A2 cambió unos 400 mV (unos 29°) con el brazo "quieto" en 90. Si el servo se deja empujar tanto por el peso,
  el PID del brazo tiene mucho que corregir (y cerca de 90 conviene un paso de barrido chico); si se movía a mano, no
  importa.
- Respuesta (9 dic 2026, noche): los movió **a mano, sin pulsos, midiendo con transportador**. La diferencia de A2 con el
  brazo "en 90" es de colocarlo a mano, no de un servo que cede. Los ángulos de esa tabla son reales (de transportador),
  no de su programa; falta saber dónde tenía el 0 de cada uno (H7).

**H7. En esa medición con transportador, ¿cómo estaba el brazo en «90» y el antebrazo en «180»?** (por ejemplo: brazo
vertical; antebrazo horizontal, o en línea con el brazo).
- Por qué: con eso esas mediciones se pasan a la escala de la web (BRAZO 90 vertical, ANTEBRAZO 175 horizontal, este
  último estimado) y sirven para comprobar las calibraciones; si en algún punto el antebrazo estaba horizontal, también
  dan el `antebrazo_horizontal` real sin escuadra.
- Respuesta (9 dic 2026, noche): **brazo en 90 = vertical** (igual que la escala de la web) y **antebrazo en 180 =
  horizontal**. Con el antebrazo horizontal, A1 da unos **2747 mV**: después de Barrer con el firmware 0.4, el ángulo de
  servo donde A1 marca eso es el `antebrazo_horizontal` medido (hoy 175, estimado). Para Corregir: brazo vertical → 90;
  antebrazo horizontal → el valor de `antebrazo_horizontal` (175 mientras no se mida). El punto de brazo vertical de la
  tabla no sirve de referencia fina (A2 dio 1522 y 1693 mV las dos veces que se colocó a mano).

**H5. ¿Pueden subir los firmwares del proyecto a la NodeMCU?** `firmware/eezybot_fw` (para la web y las pruebas) y
`firmware/lab_dinamica` (para el PID). Cada uno reemplaza al programa que tenga la placa. ¿Se resolvió el error al
subir por COM3?
- Por qué: nada de lo nuevo (sensores en la web, `ir` a un punto, PID, `capturar --pid`) funciona con sus programas
  de Adafruit. Ver también G2.
- Respuesta (9 dic 2026, informe técnico de Alex): el error de COM3 se resolvió (driver y cable nuevo). Todavía no subió los firmwares del proyecto; sigue con sus programas de Adafruit a 9600 baudios.


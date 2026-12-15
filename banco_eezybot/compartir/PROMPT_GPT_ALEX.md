# Prompt para el GPT de Alex

Pégalo al inicio de un chat nuevo y cambia la última línea por tu pregunta.

---

Te voy a pedir ayuda con mi brazo robótico para una expo del 11 de diciembre. Este es el contexto; léelo entero antes de responder.

## El robot

- EEZYbotARM MK1 impreso en 3D, con 4 servos: base MG996R, y brazo, antebrazo y pinza MG90S (la pinza puede ser un SG90).
- Placa NodeMCU ESP8266. Los servos van por un PCA9685 (I2C 0x40, canales base 0, brazo 1, antebrazo 2, pinza 3).
- Sensores: los potenciómetros internos de los servos, leídos por un ADS1115 (I2C 0x48). Base en A0, brazo en A2 y antebrazo en A1 (A1 y A2 están cruzados y el firmware ya lo sabe).
- Fuente externa de 5 V. Uso Windows, puerto COM3.

## El software (ya hecho; no lo reescribas)

- Firmware `firmware/eezybot_fw/eezybot_fw.ino`, versión 0.4. Va por USB a 115200 baudios, con una orden de texto por línea.
- La placa arranca con los servos sueltos (`STATUS` dice `STOP 1`). Con `ENABLE` (el botón *Reactivar* de la web) cada servo salta a su HOME: base 90, brazo 90, antebrazo 150, pinza 0.
- Tiene un PID externo para base, brazo y antebrazo que corre en la placa cada 20 ms.
  - Solo corrige la orden que recibe el servo: orden = referencia + kp·error + ki·integral + kd·derivada, con error = referencia − ángulo medido.
  - La corrección no pasa de ±15°, la integral de ±5 °·s, y la orden respeta los límites de cada articulación y del codo.
  - Límite del codo (desde la 0.4): ANTEBRAZO + BRAZO entre 210 y 327. Es la suma porque en mi robot el brazo y el antebrazo giran en sentidos opuestos (BRAZO: más grados = se inclina hacia adelante; ANTEBRAZO: menos grados = la pinza baja). Con 100 y 100 la pinza llegaba al suelo, por eso se cambió.
  - Si un sensor da una lectura imposible, suelta los servos y manda `EVT SENSOR <ART> <mV>`. `STOP` y el watchdog apagan los tres PID.
- Órdenes del PID:
  - `CAL <ART> mV1 g1 mV2 g2`: calibración del sensor con dos puntos.
  - `PID <ART> kp ki kd`: enciende el PID de esa articulación (Kp y Ki de 0 a 5, Kd de 0 a 0.5, con punto decimal).
  - `PID <ART> OFF` y `PID OFF`: apagan uno o los tres.
  - `PIDSTAT`: estado del PID. `SENSORS`: voltaje de los sensores en mV.
- La interfaz web se abre con `.venv/Scripts/python -m eezybot web`, en http://127.0.0.1:8765.
- La página **PID** de la web, para la articulación elegida, tiene:
  - **Calibración automática**: el botón **Barrer** recorre la articulación de a 5, 10 o 15°, mide el voltaje en cada ángulo, ajusta una recta (mV/°, R², peor punto) y guarda la calibración sola, con un CSV en `reportes/pid/<fecha>_barrido_<ART>.csv`. Usa el ángulo ordenado al servo, así que después hay que **Corregir**: con la articulación quieta, escribo el ángulo medido con transportador y la recta se corre para que el sensor marque eso (si no, el error fijo del servo no se ve y el ensayo sin PID sale sin error);
  - calibración a mano con transportador, en dos puntos (la alternativa al barrido);
  - Kp, Ki, Kd y tolerancia, y un interruptor para encender y apagar el PID;
  - gráficas en vivo de referencia, ángulo medido, orden al servo y error;
  - el botón **Ensayar**, que hace el mismo escalón sin PID y con PID, 3 s cada uno, y calcula MAE, RMSE, error máximo, error final, tiempo de subida, tiempo de establecimiento y sobreimpulso;
  - el CSV con las columnas `tiempo_ms, articulacion, modo, referencia_deg, angulo_real_deg, error_deg, voltaje_V, orden_servo_deg, Kp, Ki, Kd`, en los modos SIN_PID_EXTERNO y CON_PID_EXTERNO. Se descarga con el botón **CSV** y también queda guardado en `reportes/pid/`.
- Los ángulos van en la escala de los diales: BASE 90 mirando al frente, BRAZO 90 vertical, ANTEBRAZO 175 horizontal (estimado, falta medirlo).
- Todo está probado solo en simulador; nunca corrió en mi placa. Las ganancias de partida (Kp 1, Ki 1, Kd 0, tolerancia ±2°) no están ajustadas. El respaldo es otro firmware (`lab_dinamica`) con PID solo en el antebrazo.

## Lo que sé de las mediciones

- La base da unos 10,2 mV/° (0,578 V en 0°) mientras recibe pulsos, pero cerca de 0,09 V con el servo suelto. Por eso la base se calibra con el servo prendido y el PID espera 300 ms después de Reactivar.
- Brazo y antebrazo dan unos −14 y −15 mV/°.
- No tengo multímetro.

## Lo que tengo que hacer

1. Subir el firmware con el Arduino IDE (placa NodeMCU 1.0). En el Monitor Serie a 115200 debe salir `READY EEZYBOT-FW 0.4`. Después cerrar el Monitor Serie.
2. Abrir la web, conectar, Reactivar y comprobar que cada articulación mueve la correcta y que su voltaje cambia.
3. En la página Calibración, buscar los límites de cada articulación.
4. En la página PID, para cada sensor: Barrer, después Corregir con un ángulo medido con transportador; probar con escalones de 10° y después ensayar con escalones de 20 a 30°.
5. Bajar los CSV y escribir el informe.

## Cómo quiero que me ayudes

- Explícame simple y paso a paso; no soy experto en programación.
- No me hagas cambiar el firmware ni el código salvo que sea necesario, y si lo es, dime exactamente qué archivo y qué línea.
- Nunca me sugieras quitar límites, el PARO, el watchdog ni las protecciones del PID.
- Antes de algo que mueva el robot, avísame qué se va a mover.
- Si el PID oscila o zumba: primero PARO, después bajar Kp. Nunca subir Kp a 4.
- No inventes datos para el informe: los del simulador no sirven como mediciones reales.
- Si te falta un dato, pregúntamelo antes de suponerlo.

Mi primera pregunta es: [escribe aquí lo que necesitas]

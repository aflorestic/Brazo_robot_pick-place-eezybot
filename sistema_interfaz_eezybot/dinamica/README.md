# Laboratorio de dinámica del EEZYbotARM (guía "Dinámica de manipuladores")

Todo se corre desde la carpeta del proyecto. La primera vez hay que instalar las librerías:
`.venv/bin/pip install -r dinamica/requirements.txt`

| Paso | Comando | Resultado |
|---|---|---|
| Sesión 1 | `.venv/bin/python -m dinamica sesion1` | Tablas 1 y 2 y sus gráficas en `resultados/sesion1/` |
| Sesión 2 | `.venv/bin/python -m dinamica sesion2` | Verificación del modelo, Tablas 3 y 4 y gráficas en `resultados/sesion2/` |
| Actividad 7 | subir `firmware/lab_dinamica/lab_dinamica.ino` a la placa (ESP8266 o UNO) y correr `.venv/bin/python -m dinamica calibrar` | Tabla 5 y `lab/calibracion_lab.json` |
| Actividad 8 | `.venv/bin/python -m dinamica capturar --duracion 3 --carga 0 --ensayo 1` | El CSV de la guía en `resultados/sesion3/ensayos/` |
| Actividad 9 | `.venv/bin/python -m dinamica analizar` | Tabla 6 y gráficas de error |
| PID del antebrazo (simulado) | `.venv/bin/python -m dinamica pid` | Tabla y gráfica del ajuste en `resultados/pid_simulado/` |
| Informe | `cd dinamica/informe && npm install && node generar_informe.js` | `Informe_Lab_Dinamica_EEZYbot.docx` |

- **Masas reales**: anoten los gramos de cada pieza en `datos/parametros.json`, en `masas_medidas_g`. Después vuelvan a correr `sesion1`, `sesion2` y el informe.
- `python -m dinamica sintetico` genera datos **inventados**, solo para probar el análisis. No son mediciones.
- **Límite del codo:** `lab_dinamica` exige siempre, con o sin el PID, que antebrazo − brazo (en grados de servo) quede entre 10 y 122, igual que el banco. Si no, responde `ERR LIMIT CODO 10 122` y no se mueve. En `calibrar`, una posición rechazada solo pide otra. Estos números salen de las piezas STL: hay que confirmarlos en el brazo real.
- El firmware del laboratorio es distinto del firmware del banco (`eezybot_fw`). Para volver a usar la interfaz web hay que subir otra vez `eezybot_fw`.

## PID del antebrazo

El servo no llega justo a donde se le pide: el peso lo hace ceder un par de grados. El PID mira el
potenciómetro del antebrazo cada 20 ms y corrige la orden:

    orden = referencia + Kp × error + Ki × integral + Kd × derivada

**Todo lo de esta sección se probó solo en simulación. El robot real todavía no se ha movido con el PID.**

El mismo `lab_dinamica.ino` sirve en dos placas; se elige solo al compilar:

| Placa | Servos | Potenciómetros | Unidades de `CAL`, la línea `D` y `adc1`/`adc2` |
|---|---|---|---|
| ESP8266 (NodeMCU o D1 mini), el robot de Alex | PCA9685, canales base 0, brazo 1, antebrazo 2, pinza 3 | ADS1115 (0x48): brazo en A1, antebrazo en A2 | mV, de 0 a 4096 |
| Arduino UNO | pines directos: base D5, brazo D3, antebrazo D4, pinza D2 | A0 (brazo) y A1 (antebrazo) del UNO | cuentas, de 0 a 1023 |

Con el ADS1115 alimentado con 3V3, ninguna entrada puede pasar de 3,3 V. En el ESP8266 el pulso del servo avanza de a
0,46° (pasos del PCA9685), y la placa puede no reiniciarse al abrir el puerto: si el PID quedó encendido de antes, sigue
encendido (`PID OFF` lo apaga).

### Ajuste en la PC (no necesita el robot)

```bash
.venv/bin/python -m dinamica pid                   # sube de golpe de 120° a 150°: la prueba más exigente
.venv/bin/python -m dinamica pid --duracion 1.5    # sube suave en 1,5 s, como lo hace TRAY en el Arduino
.venv/bin/python -m dinamica pid --retraso 0       # cambia el retraso supuesto del servo (20 ms por defecto)
```

Cada uno guarda una tabla (`tabla_pid….csv`) y una gráfica (`pid_comparacion….png`). Con 20 g y 20 ms de retraso:

| Kp, Ki, Kd | De golpe: error final | De golpe: se pasó | Suave 1,5 s: error final | Suave 1,5 s: se pasó | ¿Oscila? |
|---|---|---|---|---|---|
| 0, 0, 0 (sin PID) | 2,40° | 0,00° | 2,40° | 0,00° | no |
| 4, 0, 0 | 0,72° | 4,18° | 0,66° | 4,15° | **sí, unos 9,5°** |
| 1, 0, 0 | 1,00° | 0,04° | 1,10° | 0,00° | no |
| 1, 1, 0 | 0,14° | 0,95° | 0,08° | 0,00° | no |
| 1, 1, 0.02 | 0,09° | 0,00° | 0,07° | 0,08° | no |

- El mejor subiendo de golpe es (1, 1, 0.02). Subiendo suave empata con (1, 1, 0): la diferencia es menor que lo que
  distingue el potenciómetro (0,25°).
- Que (4, 0, 0) oscile depende de los 20 ms de retraso, que son un supuesto: el modelo de `simular_sesion3.py` no los
  tiene. Con 0 o 10 ms de retraso apenas tiembla medio grado; con 40 ms oscila unos 15°. El retraso real hay que medirlo.

### En el Arduino (`firmware/lab_dinamica`)

| Orden | Qué hace |
|---|---|
| `PID kp ki kd adc1 ang1 adc2 ang2` | Enciende la corrección. `adc1` y `adc2` son las lecturas del sensor del antebrazo con su servo en `ang1` y `ang2` grados. Los decimales van con punto. Kp y Ki van de 0 a 5 y Kd de 0 a 0.1 |
| `PID OFF` | La apaga. También queda apagada cada vez que el Arduino se reinicia, por ejemplo al abrir el puerto |

Ejemplo: `PID 1 1 0.02 303 80 703 180`. Los cuatro últimos números son inventados: los de tu robot los calcula
`python -m dinamica pid` cuando ya existe la calibración de la Actividad 7, y muestra la orden lista para copiar.

- Solo corrige durante `TRAY` y hasta 3 s después de llegar. Después el servo se queda con la última orden.
- La corrección nunca pasa de 15°. La orden nunca sale de los límites del antebrazo (110 a 180) ni del codo
  (antebrazo − brazo entre 10 y 122), los mismos de `config/calibracion.json`. Con el PID encendido, `MOVE` y `TRAY`
  también rechazan un antebrazo fuera de 110 a 180. El codo lo exigen siempre.
- Cualquier byte que llegue durante el movimiento lo detiene y suelta los servos, igual que sin PID.
- Si el sensor del antebrazo da una lectura imposible, suelta los cuatro servos y responde `ERR SENSOR <lectura>`. Es imposible si está
  pegada a 0 o al tope (1023 en el UNO, 4096 mV en el ESP8266), si el ADS1115 no contesta (`ERR SENSOR -1`), si el ángulo queda fuera del recorrido, si salta más de 15° en 20 ms o si está lejos de lo
  pedido (20° al empezar, 40° en movimiento). Al soltarse, **el brazo puede caer por su peso**.
- Un cable del cursor suelto puede dejar la entrada "al aire" y dar por un momento un número creíble. Eso no siempre se puede
  detectar.

### Qué falta para probarlo con el robot real

1. Armar y probar el brazo como dice `INICIO_RAPIDO.md` y confirmar los límites del antebrazo y
   del codo.
2. Conectar el potenciómetro del antebrazo (A2 del ADS1115 en el ESP8266; A1 en el UNO), subir `lab_dinamica` con el
   Arduino IDE o `arduino-cli` (debe saludar `READY LAB-DINAMICA 1.2`) y hacer la
   Actividad 7 (`calibrar`).
3. Capturar con el PID: `.venv/bin/python -m dinamica capturar --duracion 3 --pid 1 0 0` lo enciende justo antes del
   ensayo con los números de la calibración (y sin `--pid` lo apaga). No acepta Kp de 4 o más.
4. Empezar sin carga, lento (3 s) y con ganancias bajas: primero `1 0 0`, después `1 1 0` y al final `1 1 0.02`. No
   probar Kp = 4. Tener a mano el corte de la fuente.
5. Comparar con la simulación y corregir el retraso y la caída del modelo con lo que se mida.

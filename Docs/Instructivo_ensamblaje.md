# Instructivo de ensamblaje

Pasos para armar y conectar el brazo EEZYbotARM MK1 de este proyecto: base con servo MG996R, placa ESP8266 (NodeMCU) con un
PCA9685 para los servos y un ADS1115 para leer los potenciómetros.

## Contenido

1. [Imprimir las piezas](#1-imprimir-las-piezas)
2. [Sacar el cable del potenciómetro de tres servos](#2-sacar-el-cable-del-potenciómetro-de-tres-servos)
3. [Armar la base con el MG996R](#3-armar-la-base-con-el-mg996r)
4. [Montar la torre y los servos del hombro](#4-montar-la-torre-y-los-servos-del-hombro)
5. [Montar el brazo, la palanca y las bielas](#5-montar-el-brazo-la-palanca-y-las-bielas)
6. [Montar el triángulo del codo y el antebrazo](#6-montar-el-triángulo-del-codo-y-el-antebrazo)
7. [Armar la pinza](#7-armar-la-pinza)
8. [Conectar la electrónica](#8-conectar-la-electrónica)
9. [Primer encendido](#9-primer-encendido)

## 1. Imprimir las piezas

Las piezas se imprimieron en PLA, por FDM, con Bambu Studio. Los archivos están en [`stl_3d/stl/`](../stl_3d/stl/), y
en [`stl_3d/reparadas/`](../stl_3d/reparadas/) hay versiones corregidas de las mismas mallas por si el laminador marca
errores.

| Archivo | Pieza | Cantidad |
|---|---|---|
| `EBA_01.00.001` | Torre (soporte de los servos del hombro) | 1 |
| `EBA_01.00.002_vertical_drive_arm` | Palanca vertical | 1 |
| `EBA_01.00.003_link` | Biela | 3 |
| `EBA_01.00.004_forward_drive_arm` | Brazo principal | 1 |
| `EBA_01.00.005_horizontal_arm` | Antebrazo (brazo horizontal) | 1 |
| `EBA_01.00.006_triangular_link` | Triángulo del codo | 1 |
| `EBA_01.00.009_servo_plate` | Placa de servo | 2 |
| `EBA_01.00.012_R01_claw_support` | Soporte de la pinza | 1 |
| `EBA_01.00.013_R01_right_finger` | Dedo derecho | 1 |
| `EBA_01.00.014_R01_left_finger` | Dedo izquierdo | 1 |
| `EBA_01.00.015_drive_gear` | Engranaje motriz | 1 |
| `EBA_01.00.016_R01_driven_gear` | Engranaje conducido | 1 |
| `base_subbase.3mf` | Base giratoria para el MG996R: dos piezas de base y las bolitas de su rodamiento impreso | 1 juego |

No hacen falta: `EBA_01.00.010_basement` y `EBA_01.00.011_round_plate` (la base original, para un servo chico, que aquí se
reemplazó por la del MG996R), `EBA_01.00.017_R01_ramp` y `EBA_01.00.019_ball` (rampa y pelota de demostración, opcionales)
ni `EBA_01.00.018_maestro_holder` (soporte de otra placa controladora). Las medidas y el peso estimado de cada pieza
están en [`stl_3d/medidas_piezas.csv`](../stl_3d/medidas_piezas.csv).

## 2. Sacar el cable del potenciómetro de tres servos

![Servo abierto con un cable verde soldado al terminal del medio de su potenciómetro](imagenes/ensamblaje/06_potenciometro.jpg)

El PID necesita saber en qué ángulo quedó cada servo. Para eso se lee el potenciómetro que el servo trae adentro.
Hazlo **antes de armar**, porque después los servos quedan atornillados.

1. Abre la tapa de abajo del servo de la **base** (MG996R), del **brazo** y del **antebrazo** (MG90S). La pinza no lleva sensor.
2. Suelda un cable delgado al **terminal del medio** del potenciómetro, que es el que cambia de voltaje al girar.
3. Sácalo por el mismo agujero del cable original y vuelve a cerrar el servo.
4. Marca cada cable con su articulación: van a las entradas A0, A1 y A2 del ADS1115 (paso 8).

> [!WARNING]
> El ADS1115 va alimentado con 3,3 V, así que ninguna de sus entradas puede pasar de 3,3 V. Mide con un multímetro el
> voltaje del terminal del medio en los dos extremos del giro antes de conectarlo.

## 3. Armar la base con el MG996R

![Vista explosionada de la base: dos discos unidos por columnas, el servo MG996R adentro y el plato giratorio encima](imagenes/ensamblaje/01_base.jpg)

1. Atornilla el MG996R bajo el disco de arriba, con su eje saliendo por el centro.
2. Une los dos discos con sus columnas.
3. Coloca el plato giratorio encima y atorníllalo al horn del servo.

La base del robot real mide unos 160 mm de diámetro y el plato giratorio unos 100 mm.

## 4. Montar la torre y los servos del hombro

![Vista explosionada de la torre sobre el plato giratorio, con un servo MG90S a cada costado sujeto por su placa](imagenes/ensamblaje/02_torre.jpg)

1. Atornilla la torre (`001`) al plato giratorio.
2. Coloca un MG90S a cada costado de la torre, con el eje hacia afuera, y sujétalo con su placa (`009`).

Uno de estos servos mueve el **brazo** y el otro el **antebrazo**.

## 5. Montar el brazo, la palanca y las bielas

![Vista explosionada de la torre con el brazo principal en un servo y la palanca y la biela en el otro](imagenes/ensamblaje/03_brazos.jpg)

1. Antes de fijar cada pieza a su servo, conecta la electrónica (paso 8) y pulsa **Reactivar** en la interfaz: el
   servo va a su posición de reposo (base 90°, brazo 110°, antebrazo 160°, pinza 0°, en
   [`calibracion.json`](../sistema_interfaz_eezybot/config/calibracion.json)). Monta la pieza con el brazo en esa pose.
2. Encaja el brazo principal (`004`) en el horn del servo del brazo.
3. Encaja la palanca vertical (`002`) en el otro servo y únela con una biela (`003`) hacia arriba, hacia la parte de
   atrás del antebrazo.
4. Usa tornillos M3 con tuerca en cada unión, sin apretar tanto que la articulación se trabe.

## 6. Montar el triángulo del codo y el antebrazo

![El brazo armado sobre la base, con el triángulo del codo resaltado](imagenes/ensamblaje/04_codo.jpg)

1. Une el antebrazo (`005`) a la punta del brazo principal.
2. Monta el triángulo del codo (`006`) con la **pata larga (40 mm) hacia atrás**, hacia la biela de la torre, y la
   **pata corta (20 mm) hacia adelante**, hacia la biela de la pinza.
3. Coloca las otras dos bielas: una entre la torre y el triángulo, y otra entre el triángulo y la pinza.

> [!IMPORTANT]
> Es fácil montar el triángulo al revés: revísalo antes de seguir. La vista 3D de
> la interfaz muestra el montaje correcto.

Dónde va cada biela se ve mejor en el ensamblaje completo hecho con los STL reales:

![Ensamblaje completo del EEZYbotARM hecho con las mallas STL del proyecto](../stl_3d/brazo_completo/vista_completo.png)

## 7. Armar la pinza

![Vista explosionada de la pinza: soporte, servo SG90 azul, dos engranajes y dos dedos](imagenes/ensamblaje/05_pinza.jpg)

1. Atornilla el SG90 al soporte de la pinza (`012`).
2. Pon el engranaje motriz (`015`) en el eje del servo y el engranaje conducido (`016`) a su lado, engranados.
3. Monta los dedos (`013` y `014`) y atornilla el soporte en la punta del antebrazo.

Antes de montar los dedos, deja el servo en su posición de reposo (0°) con **Reactivar**.

## 8. Conectar la electrónica

![Diagrama de conexiones entre la NodeMCU, el ADS1115, el PCA9685, la fuente de 5 V y los cuatro servos](imagenes/conexiones.png)

| Desde | Hacia | Para qué |
|---|---|---|
| NodeMCU 3V3 | VCC del PCA9685 y VDD del ADS1115 | Alimentar la lógica de los módulos |
| NodeMCU GND | GND del PCA9685 y del ADS1115 | Tierra común |
| NodeMCU D2 (SDA) | SDA del PCA9685 y del ADS1115 | Bus I2C |
| NodeMCU D1 (SCL) | SCL del PCA9685 y del ADS1115 | Bus I2C |
| ADDR del ADS1115 | GND | Dirección 0x48 (el PCA9685 queda en 0x40) |
| Fuente de 5 V (+ y −) | Bornera V+ y GND del PCA9685 | Corriente de los servos |
| Capacitor de 470 a 1000 µF | Entre V+ y GND, junto a la bornera | Amortiguar los picos de los servos |
| Servo de la base (MG996R) | Canal 0 del PCA9685 | |
| Servo del brazo (MG90S) | Canal 1 | |
| Servo del antebrazo (MG90S) | Canal 2 | |
| Servo de la pinza (SG90) | Canal 3 | |
| Potenciómetro de la base | A0 del ADS1115 | Sensor del PID |
| Potenciómetro del brazo | A1 | Sensor del PID |
| Potenciómetro del antebrazo | A2 | Sensor del PID |

![Ilustración de la NodeMCU, el PCA9685 y el ADS1115 sobre una protoboard, con la fuente y los cables de los servos](imagenes/ensamblaje/07_electronica.jpg)

> [!WARNING]
> **Nunca alimentes los servos desde la NodeMCU.** Usa una fuente externa de 5 V con su tierra unida a la de la placa.
> Con un MG996R y tres servos chicos se recomiendan **4 a 5 A**: con 2 A se queda corta y la placa se reinicia.

Los canales y las entradas están en `CANALES` y `SENSOR_CANALES` de
[`eezybot_fw.ino`](../Firmware/eezybot_fw/eezybot_fw.ino). Si cableas distinto, cámbialos ahí. El diagrama se
genera con [`imagenes/conexiones.py`](imagenes/conexiones.py).

## 9. Primer encendido

1. Revisa otra vez el triángulo del codo (paso 6).
2. Sube el firmware (pasos en el [README del sistema](../sistema_interfaz_eezybot/README.md#2-cargar-el-firmware)).
   La placa arranca con los servos **sueltos**, así que apoya el brazo para que no caiga.
3. Abre la interfaz, conecta y deja el brazo cerca de su posición de reposo antes de pulsar **Reactivar**: los servos
   saltan de golpe a esa pose.
4. Mueve cada articulación unos 5° y comprueba que se mueve la que corresponde. Si se mueve otra, cambia `CANALES`.
5. En la página **Calibración**, busca en pasos chicos hasta dónde llega cada articulación sin trabarse ni zumbar, y guarda.
6. En la página **PID**, usa **Calibración automática** en la base, el brazo y el antebrazo para convertir el voltaje de
   cada potenciómetro en grados.

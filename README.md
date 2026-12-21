# Robot Pick and Place · EEZYbotARM MK1

<p>
  <img alt="ESP8266" src="https://img.shields.io/badge/placa-ESP8266-1c2127?style=flat-square&logo=espressif&logoColor=white">
  <img alt="Firmware C++" src="https://img.shields.io/badge/firmware-C%2B%2B-00599C?style=flat-square&logo=cplusplus&logoColor=white">
  <img alt="Python" src="https://img.shields.io/badge/servidor-Python-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="React" src="https://img.shields.io/badge/interfaz-React-149ECA?style=flat-square&logo=react&logoColor=white">
  <img alt="Webots" src="https://img.shields.io/badge/simulación-Webots-E2333B?style=flat-square">
  <img alt="Control PID" src="https://img.shields.io/badge/control-PID%20externo-2A9D5C?style=flat-square">
  <a href="LICENSE.txt"><img alt="Licencia CC BY-NC" src="https://img.shields.io/badge/licencia-CC%20BY--NC-lightgrey?style=flat-square"></a>
</p>

Proyecto final de Robótica (ESIS 2026): brazo EEZYbotARM MK1 (diseño de daGHIZmo, CC BY-NC) con banco de pruebas, PID externo con potenciómetros leídos por un ADS1115, simulación en Webots y modelos 3D.

<table>
  <tr>
    <th>Video demostrativo</th>
    <th>Interfaz del banco de pruebas</th>
  </tr>
  <tr>
    <td width="50%"><a href="Videos/01_demo_pick_and_place.mp4"><img src="Videos/miniatura_demo.jpg" alt="Video del robot real haciendo pick and place, controlado desde la interfaz web"></a></td>
    <td width="50%"><img src="sistema_interfaz_eezybot/capturas/interfaz_control.jpg" alt="Interfaz web del banco de pruebas, página Control: maqueta 3D del brazo, diales, telemetría, ir a un punto y pick & place automático"></td>
  </tr>
  <tr>
    <td>El robot real moviendo una pieza, controlado desde la interfaz (haz clic para verlo).</td>
    <td>Página Control de la interfaz web, aquí conectada al robot simulado.</td>
  </tr>
</table>

**Documentos:** [artículo de la U2](Docs/U2_Memoria_Tecnica_EEZYbotARM_PID.pdf) · [memoria técnica de la U1](Docs/U1_Memoria_Tecnica_PickPlace_4GDL.pdf) · [póster](Docs/Poster_Exposicion.pdf) · [instructivo de ensamblaje](Docs/Instructivo_ensamblaje.md)

## Integrantes del proyecto

- Alex Javier Flores Ticona
- Samuel Pablo Aquima Ibañez
- Breyan Yerson Huisa Condori
- Alexis Sebastian Flores Ccalli
- Diana Carolina Espinoza Yufra

## Contenido

| Carpeta o archivo | Qué hay |
|---|---|
| [`stl_3d/`](stl_3d/) | STL originales, piezas reparadas, ensamblaje completo y medidas de las piezas. Los OBJ que usa la simulación están en `robot_webots/meshes/`. |
| [`sistema_interfaz_eezybot/`](sistema_interfaz_eezybot/) | Sistema de pruebas con interfaz web: paquete Python `eezybot`, interfaz React, simulador del robot, laboratorio de dinámica, configuración y tests. Ver su [README](sistema_interfaz_eezybot/README.md) e [INICIO_RAPIDO](sistema_interfaz_eezybot/INICIO_RAPIDO.md). |
| [`Firmware/`](Firmware/) | Firmware del ESP8266 (PCA9685 + ADS1115): `eezybot_fw` (banco de pruebas y PID de las tres articulaciones) y `lab_dinamica` (laboratorio de dinámica). |
| [`Docs/`](Docs/) | [Instructivo de ensamblaje](Docs/Instructivo_ensamblaje.md) con diagrama de conexiones, [documentación del proyecto](Docs/Instrucciones.md) (material y modificaciones), [artículo de la U2](Docs/U2_Memoria_Tecnica_EEZYbotARM_PID.pdf) (este robot y su PID), [memoria técnica de la U1](Docs/U1_Memoria_Tecnica_PickPlace_4GDL.pdf) (diseño y simulación de la primera unidad) y [póster](Docs/Poster_Exposicion.pdf). |
| [`Videos/`](Videos/) | [Demo de pick and place](Videos/01_demo_pick_and_place.mp4) con subtítulos ([también en .srt](Videos/01_demo_pick_and_place.srt)) y [pick and place en la mesa](Videos/02_pick_and_place_en_mesa.mp4). |
| [`robot_webots/`](robot_webots/) | Simulación en Webots (`worlds/eezybotarm.wbt`), controlador, scripts de MATLAB (DH, Jacobiano, trayectorias) y figuras de análisis. Ver su [README](robot_webots/README.md). |
| [`GUIA_ONSHAPE.md`](GUIA_ONSHAPE.md) | Guía del ensamblaje en Onshape. |

## Cómo replicarlo

### Arquitectura

<p align="center">
  <img src="Docs/imagenes/arquitectura.png" alt="Arquitectura del sistema: computadora con la interfaz web, NodeMCU ESP8266, PCA9685, ADS1115 y los cuatro servos">
</p>

### Materiales

| Cantidad | Componente | Uso |
|---|---|---|
| 1 | NodeMCU ESP8266 con cable micro USB de datos | Controlador: firmware, límites y PID |
| 1 | Módulo PCA9685 (16 canales, I2C) | Pulsos de los cuatro servos |
| 1 | Módulo ADS1115 (ADC de 16 bits, I2C) | Lee los potenciómetros de tres servos |
| 1 | Servo MG996R | Base |
| 2 | Servo MG90S | Brazo y antebrazo |
| 1 | Servo SG90 | Pinza |
| 1 | Fuente externa de 5 V, de 4 a 5 A | Solo para los servos |
| 1 | Capacitor electrolítico de 470 a 1000 µF | Línea de los servos |
| – | Protoboard, cables Dupont y cable delgado | Conexiones y cables de los potenciómetros |
| – | Tornillos M3 con tuerca | Articulaciones |
| 1 juego | Piezas impresas en PLA ([lista](Docs/Instructivo_ensamblaje.md#1-imprimir-las-piezas)) | Estructura |

**Herramientas:** destornillador, cautín y estaño, y multímetro.
**Programas:** [Python 3.9 o más nuevo](https://www.python.org/downloads/) y [Arduino IDE](https://www.arduino.cc/en/software) con el soporte para ESP8266. En Windows, el driver CP210x o CH340, según el chip USB de la placa.

### Pasos

1. **Imprimir y armar.** Sigue el [instructivo de ensamblaje](Docs/Instructivo_ensamblaje.md): piezas y cantidades,
   cómo sacar el cable de los potenciómetros y cómo montar la base, la torre, el codo y la pinza.
2. **Conectar.** Los servos van a los canales 0 a 3 del PCA9685 y los potenciómetros a A0, A1 y A2 del ADS1115, los dos
   en el bus I2C de la NodeMCU (D2 = SDA, D1 = SCL). La tabla completa está en el
   [paso 8 del instructivo](Docs/Instructivo_ensamblaje.md#8-conectar-la-electrónica).

   ![Diagrama de conexiones entre la NodeMCU, el ADS1115, el PCA9685, la fuente de 5 V y los cuatro servos](Docs/imagenes/conexiones.png)

3. **Cargar el firmware.** Abre `Firmware/eezybot_fw/eezybot_fw.ino` en el Arduino IDE, elige la placa
   *NodeMCU 1.0 (ESP-12E Module)* y su puerto, y pulsa **Subir**. En el Monitor Serie, a 115200 baudios, debe aparecer
   `READY EEZYBOT-FW 0.4`. Después cierra el Monitor Serie: el puerto solo admite un programa a la vez.
4. **Instalar y abrir la interfaz.** En `sistema_interfaz_eezybot/`, doble clic en `instalar.command` (Mac) o
   `instalar.bat` (Windows), y después en `iniciar.command` o `iniciar.bat`. Se abre el navegador en
   `http://127.0.0.1:8765`; pulsa la tecla de conectar cuando la luz testigo encuentre la placa.
5. **Calibrar.** La placa arranca con los servos sueltos: deja el brazo cerca de su posición de reposo y pulsa
   **Reactivar**. En **Calibración**, busca en pasos chicos los límites de cada articulación y guárdalos. En **PID**, usa
   **Calibración automática** en la base, el brazo y el antebrazo.
6. **Usar.** En **Control**, mueve el brazo con los diales. Para el pick and place automático, lleva la pinza al
   objeto y pulsa **Fijar A aquí**, llévala al destino y pulsa **Fijar B aquí**, elige **Solo A → B** o **Ida y vuelta**
   y pulsa **Iniciar**. La tecla roja **Paro** (o Esc) suelta los servos al instante.

Todos los comandos y opciones están en el [README del sistema](sistema_interfaz_eezybot/README.md).

### Problemas frecuentes

| Problema | Qué revisar |
|---|---|
| La placa no aparece en la lista | El cable solo carga y no transmite datos, o en Windows falta el driver CP210x o CH340. |
| «Puerto ocupado» al subir o al conectar | Cierra el Monitor Serie del Arduino IDE o la otra ventana de la interfaz. |
| La placa se reinicia al mover el brazo | Caída de voltaje: fuente de 4 a 5 A, tierra común y el capacitor junto a la bornera. |
| Al mover una articulación se mueve otra | El servo está en otro canal: cambia `CANALES` en el firmware y vuelve a subirlo. |
| El brazo se suelta solo | Es el watchdog: si la interfaz deja de hablar con la placa 2 s, suelta los servos. Pulsa **Reactivar**. |
| Un movimiento responde `ERR LIMIT` | El ángulo está fuera de los límites o del límite del codo: calibra, no quites la validación. |
| El PID no se enciende | El sensor marca a más de 10° del servo: repite la calibración automática de esa articulación. |

## Probarlo sin el robot

1. **Banco de pruebas con el robot simulado:** en `sistema_interfaz_eezybot/`, doble clic en `instalar.command` (Mac) o
   `instalar.bat` (Windows) y después en `iniciar-simulador.command` o `iniciar-simulador.bat`. Se abre el navegador
   con el banco conectado a un robot simulado. Los pasos completos están en
   [INICIO_RAPIDO.md](sistema_interfaz_eezybot/INICIO_RAPIDO.md).
2. **Simulación en Webots:** abre `robot_webots/worlds/eezybotarm.wbt` en Webots R2025a y pulsa Play. Los
   controles están en el [README de Webots](robot_webots/README.md).

   ![El brazo en la simulación de Webots, llevando el cubo de un pedestal al otro](robot_webots/capturas/2_transporte.jpg)

## Archivos grandes (Git LFS)

Los STL, OBJ, 3MF, DOCX y PDF van con **Git LFS** (los videos no) (ver `.gitattributes`). Instálalo antes de clonar:

```
git lfs install
```

Si ya clonaste sin Git LFS, esos archivos quedan como textos de unos 130 bytes: bájalos con `git lfs pull`.

## Licencia

El diseño mecánico es de daGHIZmo ([Thingiverse 1015238](https://www.thingiverse.com/thing:1015238)), licencia
CC BY-NC. Ver [LICENSE.txt](LICENSE.txt) y el texto original del autor en
[stl_3d/thingiverse_original.txt](stl_3d/thingiverse_original.txt).

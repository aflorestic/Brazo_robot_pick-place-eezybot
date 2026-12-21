# Robot Pick and Place · EEZYbotARM MK1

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

**Documentos:** [artículo de la U2](Docs/U2_Memoria_Tecnica_EEZYbotARM_PID.pdf) · [memoria técnica de la U1](Docs/U1_Memoria_Tecnica_PickPlace_4GDL.pdf) · [póster](Docs/POSTER_EXPOSICiON.pdf) · [instrucciones de ensamblaje](Docs/Instrucciones.md)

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
| [`Docs/`](Docs/) | [Instrucciones de ensamblaje](Docs/Instrucciones.md) (material y modificaciones), [artículo de la U2](Docs/U2_Memoria_Tecnica_EEZYbotARM_PID.pdf) (este robot y su PID), [memoria técnica de la U1](Docs/U1_Memoria_Tecnica_PickPlace_4GDL.pdf) (diseño y simulación de la primera unidad) y [póster](Docs/POSTER_EXPOSICiON.pdf). |
| [`Videos/`](Videos/) | [Demo de pick and place](Videos/01_demo_pick_and_place.mp4) con subtítulos ([también en .srt](Videos/01_demo_pick_and_place.srt)) y [pick and place en la mesa](Videos/02_pick_and_place_en_mesa.mp4). |
| [`robot_webots/`](robot_webots/) | Simulación en Webots (`worlds/eezybotarm.wbt`), controlador, scripts de MATLAB (DH, Jacobiano, trayectorias) y figuras de análisis. Ver su [README](robot_webots/README.md). |
| [`GUIA_ONSHAPE.md`](GUIA_ONSHAPE.md) | Guía del ensamblaje en Onshape. |

## Materiales

| Material | Función / Uso |
|---|---|
| **Estructura en PLA** | Piezas del brazo EEZYbotARM MK1 (4 grados de libertad) impresas en 3D. |
| **4 servomotores** | Actuadores para base, brazo, antebrazo y pinza (con lectura del potenciómetro interno en las tres articulaciones principales). |
| **NodeMCU ESP8266** | Microcontrolador principal; ejecuta el firmware, los límites de seguridad, el *watchdog* y el control PID externo cada 20 ms. |
| **PCA9685** | Módulo controlador PWM de 16 canales (50 Hz) por I²C para controlar los 4 servos. |
| **ADS1115** | Conversor ADC de 16 bits por I²C (`0x48`) que lee el potenciómetro interno de tres servos para medir su ángulo real. |
| **Fuente de 5 V** | Alimentación externa dedicada exclusivamente para los servomotores. |
| **Protoboard y cables Dupont** | Montaje e interconexión del circuito (bus I²C en pines `D2` y `D1`). |
| **Software (C++, Python y React)** | Firmware de la placa, servidor/simulador en Python e interfaz web 3D en React (software libre). |

## Arquitectura y conexiones

### Arquitectura del sistema

<p align="center">
  <img src="Docs/imagenes/arquitectura.png" alt="Arquitectura del sistema: PC con interfaz web, NodeMCU ESP8266, PCA9685, ADS1115 y 4 servos" width="650">
</p>

### Diagrama de conexiones

<p align="center">
  <img src="Docs/imagenes/conexion.png" alt="Diagrama de conexiones entre NodeMCU ESP8266, PCA9685, ADS1115, servos y fuente de 5 V" width="650">
</p>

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

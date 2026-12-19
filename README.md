# Robot Pick and Place · EEZYbotARM MK1

Proyecto final de Robótica (ESIS 2026): brazo EEZYbotARM MK1 (diseño de daGHIZmo, CC BY-NC) con banco de pruebas, PID externo con potenciómetros leídos por un ADS1115, simulación en Webots y modelos 3D.

[Interfaz web del banco de pruebas, página Control: maqueta 3D del brazo, diales, telemetría, ir a un punto y pick & place automático](sistema_interfaz_eezybot/capturas/interfaz_control.jpg)

*Interfaz web del banco de pruebas (página Control), aquí conectada al robot simulado.*

**Video demostrativo:** [video.mp4](video.mp4) · **Póster:** [poster_A0.pdf](poster_A0.pdf)

## Integrantes del proyecto

- Alex Javier Flores Ticona
- Samuel Pablo Aquima Ibañez
- Breyan Yerson Huisa Condori
- Alexis Sebastion Flores Ccalli
- Diana Emily Espinoza Yufra

## Contenido

| Carpeta o archivo | Qué hay |
|---|---|
| [`banco_eezybot/`](sistema_interfaz_eezybot/) | Banco de pruebas: firmware (ESP8266 + PCA9685 + ADS1115), paquete Python `eezybot`, interfaz web, laboratorio de dinámica, configuración y tests. Ver su [README](sistema_interfaz_eezybot/README.md) e [INICIO_RAPIDO](sistema_interfaz_eezybot/INICIO_RAPIDO.md). |
| [`robot_webots/`](robot_webots/) | Simulación en Webots (`worlds/eezybotarm.wbt`), controlador, scripts de MATLAB (DH, Jacobiano, trayectorias) y figuras de análisis. Ver su [README](robot_webots/README.md). |
| [`stl_3d/`](STL_3D/) | STL originales, piezas reparadas, ensamblaje completo y medidas de las piezas. |
| [`GUIA_ONSHAPE.md`](GUIA_ONSHAPE.md) | Guía del ensamblaje en Onshape. |
| [`video.mp4`](video.mp4) · [`poster_A0.pdf`](poster_A0.pdf) | Video demostrativo y póster del proyecto. |

## Probarlo sin el robot

1. **Banco de pruebas con el robot simulado:** en `banco_eezybot/`, doble clic en `instalar.command` (Mac) o
   `instalar.bat` (Windows) y después en `iniciar-simulador.command` o `iniciar-simulador.bat`. Se abre el navegador
   con el banco conectado a un robot simulado. Los pasos completos están en
   [INICIO_RAPIDO.md](sistema_interfaz_eezybot/INICIO_RAPIDO.md).
2. **Simulación en Webots:** abre `robot_webots/worlds/eezybotarm.wbt` en Webots R2025a y pulsa Play. Los
   controles están en el [README de Webots](robot_webots/README.md).

   ![El brazo en la simulación de Webots, llevando el cubo de un pedestal al otro](robot_webots/capturas/2_transporte.jpg)

## Archivos grandes (Git LFS)

Los STL, OBJ, 3MF, DOCX, PDF y MP4 van con **Git LFS** (ver `.gitattributes`). Instálalo antes de clonar:

```
git lfs install
```

Si ya clonaste sin Git LFS, esos archivos quedan como textos de unos 130 bytes: bájalos con `git lfs pull`.

## Licencia

El diseño mecánico es de daGHIZmo ([Thingiverse 1015238](https://www.thingiverse.com/thing:1015238)), licencia
CC BY-NC. Ver [LICENSE.txt](LICENSE.txt) y el texto original del autor en
[stl_3d/thingiverse_original.txt](STL_3D/thingiverse_original.txt).

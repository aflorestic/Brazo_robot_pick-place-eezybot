# Robot Pick and Place · EEZYbotARM MK1

Proyecto final de Robótica (ESIS 2026): brazo EEZYbotARM MK1 (diseño de daGHIZmo, CC BY-NC) con banco de pruebas, PID externo con potenciómetros leídos por un ADS1115, simulación en Webots y modelos 3D.

## Integrantes

- Alex Javier Flores Ticona
- Samuel Pablo Aquima Ibañez
- Breyan Yerson Huisa Condori
- Alexis Sebastion Flores Ccalli
- Diana Emily Espinoza Yufra

## Contenido

| Carpeta | Qué hay |
|---|---|
| `banco_eezybot/` | Banco de pruebas: firmware (ESP8266 + PCA9685 + ADS1115), paquete Python `eezybot`, interfaz web, laboratorio de dinámica, configuración y tests. Ver su `README.md` e `INICIO_RAPIDO.md`. |
| `robot_webots/` | Simulación en Webots (`worlds/eezybotarm.wbt`), controlador, scripts de MATLAB (DH, Jacobiano, trayectorias) y figuras de análisis. |
| `stl_3d/` | STL originales, piezas reparadas, ensamblaje completo y medidas de las piezas. |
| `GUIA_ONSHAPE.md` | Guía del ensamblaje en Onshape. |

## Archivos grandes

Los STL, OBJ, 3MF y DOCX van con **Git LFS** (ver `.gitattributes`). Antes de clonar o subir:

```
git lfs install
```

Los videos (`*.mp4`) no se suben a git; guárdalos aparte (Drive, etc.).

## Licencia

El diseño mecánico es de daGHIZmo (Thingiverse 1015238), licencia CC BY-NC. Ver `LICENSE.txt`.
# Brazo_robot_pick-and-place-eezybot_implmentacion

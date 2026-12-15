# EEZYbotARM en Webots

Simulación del brazo robótico EEZYbotARM MK1 (diseño de **daGHIZmo**, licencia CC BY-NC) armado a partir del ensamblaje `robot_1` de Onshape. La demo recoge el cubo rojo de un pedestal y lo lleva al otro (A ↔ B), en bucle.

![transporte](capturas/2_transporte.jpg)

## Cómo abrirla

1. Abre Webots (R2025a).
2. **File → Open World…** y elige `worlds/eezybotarm.wbt`.
3. Pulsa ▶ (Play). La demo arranca sola en modo AUTOMÁTICO.

La primera vez Webots descarga de internet el suelo y el fondo (`RectangleArena`, `TexturedBackground`).

## Controles (haz clic en la vista 3D primero)

| Tecla | Acción |
|---|---|
| `M` | Cambiar entre modo AUTOMÁTICO y MANUAL |
| `←` / `→` | Girar la base (manual) |
| `↑` / `↓` | Alejar / acercar la pinza (manual) |
| `W` / `S` | Subir / bajar (manual) |
| `O` / `C` | Abrir / cerrar la pinza (manual) |
| `H` | Volver a la posición inicial (manual) |
| `T` | Prueba final: va al punto de `controllers/eezybot_demo/objetivo.txt` (x y z en mm) |

## Qué hay dentro

| Carpeta | Contenido |
|---|---|
| `worlds/eezybotarm.wbt` | Mundo: brazo, 2 pedestales (A y B) y cubo rojo de 12 mm |
| `controllers/eezybot_demo/` | Controlador Python: cinemática inversa, demo del cubo, prueba final y modo manual |
| `meshes/` | Las piezas del brazo: STL originales y OBJ optimizados (los que usa Webots). La rampa (017) y la pelota (019) ya no se usan en el mundo |
| `tools/stl_a_obj.py` | Convierte los STL en OBJ con vértices compartidos (5–6 veces menos vértices) |
| `tools/generar_mundo.py` | Regenera el mundo desde las poses de Onshape (`tools/poses_onshape.json`) |
| `tools/probar.ps1` | Prueba automática sin ventana |
| `capturas/` | Imágenes de la simulación |

## Cómo funciona

- **Motores:** los 4 servos del brazo (base, hombro, palanca 002 que mueve el brazo horizontal 005, pinza). Todos los maneja el mismo controlador, como la tarjeta Pololu Maestro del original.
- **Paralelogramos:** las 3 bielas 003 y el triángulo 006 son cuerpos con su propia articulación. El controlador los mueve igual que el mecanismo real, así que la pinza siempre queda horizontal.
- **Física:** gravedad, masas de cada pieza y fricción. El agarre es real: si la pinza no aprieta, el cubo se cae.
- **Pinza:** las zonas de contacto de los dedos quedan paralelas al sujetar el cubo de 12 mm, así el apriete no lo empuja hacia fuera.
- **Cinemática inversa:** se le da la posición del objeto (giro, distancia, altura) y calcula los ángulos de los servos.
- **"Visión":** antes de cada recogida el controlador lee dónde está el cubo con el supervisor de Webots, como lo haría una cámara. Si se cae, lo vuelve a colocar en el pedestal A.

## Prueba automática

```bash
powershell -ExecutionPolicy Bypass -File tools\probar.ps1 -ciclos 10
```

Resultado verificado: **6 de 6 ciclos correctos**. El cubo se levanta 45 mm y se entrega a 0.1–3.4 mm del centro del pedestal.

## Limitaciones

- Los servos del brazo y los tornillos no están modelados porque no venían en los archivos.
- Las colisiones entre piezas del propio brazo están desactivadas (`selfCollision FALSE`). En el mecanismo real las piezas también se cruzan, en planos distintos. Solo los dedos tocan el cubo.
- El cubo se redujo de 14 a 12 mm para que las almohadillas de la pinza queden paralelas al sujetarlo.

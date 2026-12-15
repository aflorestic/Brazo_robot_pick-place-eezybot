# EEZYbotARM MK1 en Onshape

Diseño original: **daGHIZmo** – https://www.thingiverse.com/thing:1015238
Licencia: Creative Commons BY-NC (citar al autor, sin uso comercial).

**Documento en Onshape:** https://cad.onshape.com/documents/d0921c572f201bc8f2d44c04
(*Ensamblaje 1* ya tiene el brazo **armado en su posición**: 17 piezas, incluidas 3 bielas 003 y 2 placas 009; sin el soporte 018, que no es parte del brazo. Faltan solo los mates si quieres que se mueva — Paso 4 en adelante).

## Archivos

- `stl_3d/stl/` – 17 piezas para importar a Onshape (unidades: **milímetros**)
- `stl_3d/brazo_completo/vista_completo.png` – vista del robot armado
- `stl_3d/thingiverse_original.txt`, `LICENSE.txt` – textos originales del autor

## Lista de piezas

| # | Archivo | Qué es | Tamaño (mm) | Cant. |
|---|---|---|---|---|
| 010 | basement | Base fija (aloja el servo de giro) | 95 × 88 × 31 | 1 |
| 011 | round_plate | Plato giratorio sobre la base | 72 × 72 × 8.5 | 1 |
| 001 | (cuerpo) | Torre: sostiene los 2 servos de los brazos | 52 × 61 × 53 | 1 |
| 009 | servo_plate | Placa para fijar servo | 34 × 26 × 2.5 | **2** |
| 002 | vertical_drive_arm | Palanca corta del servo (brazo vertical) | 46.5 × 13 × 7.5 | 1 |
| 004 | forward_drive_arm | Brazo principal (el de ventanas) | 92.5 × 29 × 15 | 1 |
| 005 | horizontal_arm | Brazo horizontal largo | 127.5 × 15 × 8 | 1 |
| 003 | link | Biela recta (paralelogramo) | 92 × 12 × 5 | **3** |
| 006 | triangular_link | Eslabón triangular (codo) | 9 × 58 × 29 | 1 |
| 012 | claw_support | Soporte de la pinza + servo pinza | 54 × 25 × 38 | 1 |
| 013 | right_finger | Dedo derecho | 58 × 14 × 9 | 1 |
| 014 | left_finger | Dedo izquierdo | 58 × 14.5 × 9 | 1 |
| 015 | drive_gear | Engranaje motor (en el servo) | 20 × 20 × 5 | 1 |
| 016 | driven_gear | Engranaje conducido | 28 × 21.5 × 7 | 1 |
| 018 | maestro_holder | *Accesorio*: soporte de la tarjeta controladora (no es parte del brazo) | 33 × 21 × 50 | opc. |
| 017 | ramp | *Accesorio*: rampa para la pelota (no es parte del brazo) | 131 × 114 × 112 | opc. |
| 019 | ball | *Accesorio*: pelota | Ø12 | opc. |

Hardware real: 4 micro servos SG90/MG90S, tornillos y tuercas (ver instrucciones de Thingiverse/Instructables), controlador (Pololu Maestro o Arduino).

---

## Paso 1 – Crear el documento

1. Entra a https://cad.onshape.com e inicia sesión (cuenta educativa gratis).
2. **Create → Document** → nombre: `eezybotarm`.

## Paso 2 – Importar las piezas

1. Abajo a la izquierda: **+ → Import…**
2. Selecciona las 17 piezas `EBA_01.00.*.STL` de `stl_3d/stl/`.
3. Unidades: **Millimeter**. Deja marcado *Create a new Part Studio for each file*.
4. Renombra cada pestaña con el nombre corto (base, plato, torre, brazo_principal…).

> Los STL entran como **malla** (mesh): se ven y se pueden ensamblar, pero no se pueden editar sus medidas.

## Paso 3 – Crear el ensamblaje

1. **+ → Create Assembly** → nombre: `ensamble_robot`.
2. **Insert** → inserta la **base (010)** primero → clic derecho → **Fix**.
3. Inserta el resto de piezas una por una (sin la rampa ni la pelota).

## Paso 4 – Mate connectors en mallas

Como son mallas, Onshape a veces no detecta el centro de los agujeros. Para cada unión:

1. En el Part Studio de la pieza: **Mate connector** → *Owner type: Part* → haz clic en el borde del agujero (o en 2–3 vértices del agujero y usa *Centroid*).
2. Orienta el eje **Z** a lo largo del eje del agujero.
3. Repite en la pieza con la que se une. En el ensamble, los mates usarán esos conectores.

## Paso 5 – Uniones (mates)

Mira `stl_3d/brazo_completo/vista_completo.png` como referencia.

| Unión | Piezas | Mate | Movimiento |
|---|---|---|---|
| J1 – giro de la base | 010 base ↔ 011 plato | **Revolute** (eje vertical) | Gira toda la torre |
| — | 011 plato ↔ 001 torre | **Fastened** | Fijo |
| J2 – hombro | 001 torre ↔ 004 brazo principal | **Revolute** | Sube/baja el brazo |
| J3 – codo (motor) | 001 torre ↔ 002 palanca vertical | **Revolute** (mismo eje que J2) | Mueve el codo |
| — | 002 palanca ↔ 003 biela | **Revolute** | Paralelogramo |
| — | 004 brazo principal ↔ 006 triangular | **Revolute** | Codo |
| — | 003 biela ↔ 006 triangular | **Revolute** | Cierra el paralelogramo |
| — | 006 triangular ↔ 005 brazo horizontal | **Revolute** | Brazo horizontal |
| — | 005 brazo horizontal ↔ 012 soporte pinza | **Revolute** | Mantiene la pinza horizontal |
| J4 – pinza | 012 ↔ 015 / 016 engranajes | **Revolute** ×2 + **Gear relation** (relación 1) | Abre/cierra |
| — | 015 ↔ 013 dedo der., 016 ↔ 014 dedo izq. | **Fastened** | Dedos siguen al engranaje |
| — | 001 torre ↔ 009 placa servo, 018 soporte | **Fastened** | Fijos |

Consejos:
- Si una pieza "salta" al poner un mate, usa **Flip primary axis** o cambia el desfase en el diálogo.
- Tras cerrar el paralelogramo (002-003-006-004), arrastra el brazo: debe moverse sin romperse. Si se bloquea, revisa que J2 y J3 compartan eje.
- Para la pinza: **Mate → Relations → Gear**, selecciona los dos revolutes, relación 1 y marca *Reverse*.

## Paso 6 – Animar (opcional)

Clic derecho sobre un mate Revolute → **Animate** → define el rango (por ejemplo, 0° a 90°) para mostrar el movimiento.

## Paso 7 – Exportar para imprimir

Las piezas ya son STL: se imprimen directo desde `stl_3d/stl/`.
PLA, capa 0.2 mm, relleno 20–30 %. Total aproximado: 100–130 g sin la rampa.

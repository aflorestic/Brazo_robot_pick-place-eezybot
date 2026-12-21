# 📁 Documentación del proyecto

En esta carpeta se encuentra la documentación técnica y académica del proyecto, incluyendo las instrucciones de ensamblado, los materiales utilizados para la impresión 3D, las modificaciones realizadas al diseño original y el artículo científico (paper).

## 1. Instrucciones de ensamblado

Para el proceso de ensamblado del brazo robótico se tomó como referencia el siguiente videotutorial, en el cual se detalla el montaje de los componentes mecánicos y la instalación de los servomotores.

[![Video de ensamblado del brazo robótico](https://img.youtube.com/vi/cZBtzuyKoHM/maxresdefault.jpg)](https://www.youtube.com/watch?v=cZBtzuyKoHM)

> Haz clic en la imagen para reproducir el video de ensamblado en YouTube.

El paso a paso de este robot, con su base para el MG996R, los potenciómetros y las conexiones, está en el
[instructivo de ensamblaje](./Instructivo_ensamblaje.md).

## 2. Material de impresión 3D

Las piezas estructurales del brazo robótico fueron fabricadas mediante impresión 3D.

| Característica | Especificación |
|----------------|----------------|
| Material de impresión | PLA (Ácido Poliláctico) |
| Tecnología de impresión | FDM (Modelado por Deposición Fundida) |
| Software de laminado | Bambu Studio |
| Formato de los modelos | STL |

La elección del PLA se debe a las siguientes características:

- Facilidad de impresión y manipulación.
- Buena precisión dimensional.
- Bajo peso de las piezas impresas.
- Rigidez adecuada para el prototipo.
- Bajo costo de fabricación.
- Buena calidad de acabado superficial.
## 3. Modificaciones al diseño original

### Adaptación de la base para el servomotor MG996R

Durante el desarrollo del proyecto se realizó una modificación en la base del brazo robótico para permitir la instalación de un servomotor **MG996R**.

La elección de este servomotor se fundamentó en la necesidad de disponer de un mayor torque para realizar el movimiento rotacional de la base, considerando la carga mecánica generada por la estructura del brazo y sus componentes.

Debido a las dimensiones físicas del MG996R, fue necesario adaptar el diseño original de la base para garantizar su correcta instalación y fijación.

Esta modificación tuvo como finalidad:

- Proporcionar el torque necesario para el movimiento de la base.
- Mejorar la estabilidad durante los movimientos rotacionales.
- Reducir el esfuerzo mecánico exigido al servomotor.
- Garantizar una adecuada integración del servomotor con la estructura.

> [!IMPORTANT]
> El diseño de la base utilizado en este proyecto presenta modificaciones respecto al mostrado en el videotutorial de referencia, debido a la implementación del servomotor MG996R. Se debe considerar esta diferencia durante el proceso de ensamblado.

## 4. Documentación académica

En esta carpeta se incluye la documentación académica y técnica correspondiente al desarrollo del brazo robótico Pick and Place de 4 grados de libertad (4 GDL).

### 4.1. Memoria técnica de la Unidad II (artículo)

Artículo sobre el robot construido en la segunda unidad: el EEZYbotARM MK1 con ESP8266, PCA9685 y ADS1115, su firmware con límites de seguridad, el banco de pruebas, la cinemática y el control PID externo de la base, el brazo y el antebrazo, con los ensayos en simulación y en el robot real.

📄 [Visualizar memoria técnica de la Unidad II](./U2_Memoria_Tecnica_EEZYbotARM_PID.pdf)

### 4.2. Memoria técnica de la Unidad I

Documento que presenta los fundamentos teóricos, el diseño, la metodología, la implementación y los resultados obtenidos durante el desarrollo del proyecto en la primera unidad del curso.

📄 [Visualizar memoria técnica de la Unidad I](./U1_Memoria_Tecnica_PickPlace_4GDL.pdf)

### 4.3. Póster de exposición

Material gráfico utilizado durante la exposición del proyecto, que resume los objetivos, los materiales, la metodología, el funcionamiento y los resultados obtenidos realizados en la segunda unidad del curso.

📊 [Visualizar póster de exposición](./POSTER_EXPOSICiON.pdf)
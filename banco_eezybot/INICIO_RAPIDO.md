# Inicio rápido · Banco EEZYbot

Software para hacer las pruebas de funcionamiento del brazo EEZYbotARM MK1 desde tu laptop.
Funciona en **Mac**, **Windows** y **Linux**, y no necesita internet una vez instalado.

> ¿Te pasaron el proyecto? Lee primero [PARA_ALEX.md](PARA_ALEX.md): dice cómo vamos y qué falta.

## 1. Lo que necesitas instalar (una sola vez)

1. **Python 3.9 o más nuevo**: <https://www.python.org/downloads/>
   En Windows, marca la casilla **"Add python.exe to PATH"** al instalar.
2. **Arduino IDE** (para subir el firmware a la placa): <https://www.arduino.cc/en/software>
   Para el **ESP8266** agrega su soporte: Archivo → Preferencias → "URLs adicionales de gestor de placas":
   `https://arduino.esp8266.com/stable/package_esp8266com_index.json`, y después Herramientas → Placa → Gestor de
   placas → instala **esp8266**.
3. Solo en Windows, si la placa no aparece: el driver de su chip USB. Míralo impreso cerca del conector:
   **CH340** (driver de WCH, común en clones de Arduino y en la Wemos D1 mini) o **CP2102** (driver CP210x de
   Silicon Labs, común en la NodeMCU).

## 2. Instalar el banco

Descomprime la carpeta donde quieras y, **ya descomprimida** (no desde adentro del zip), haz **doble clic** en:

| Mac | Windows |
|---|---|
| `instalar.command` | `instalar.bat` |

Tarda unos minutos (también instala lo del laboratorio de dinámica). Al final debe decir **Listo**.

> En Mac, si dice que no se puede abrir porque es de un desarrollador no identificado: ve a **Ajustes del Sistema →
> Privacidad y seguridad** y pulsa **Abrir igualmente** (en versiones viejas de macOS: clic derecho sobre el archivo →
> **Abrir** → **Abrir**). Solo hace falta la primera vez.

## 3. Practicar sin el robot

Doble clic en `iniciar-simulador.command` (Mac) o `iniciar-simulador.bat` (Windows). Se abre el navegador con el
banco conectado a un **robot simulado**: puedes mover los diales, ver el 3D y correr las pruebas sin riesgo.

Para cerrarlo, en la ventana negra que se abrió: **Ctrl + C** (en Windows pregunta si quieres terminar el trabajo por
lotes: responde **S**).

## 4. Preparar el robot real

0. **Antes de energizar**, revisa el triángulo del codo (pieza 006): la pata larga va hacia atrás y la corta hacia
   adelante. La maqueta 3D del banco muestra el montaje correcto.
1. **Cableado con ESP8266** (el caso del robot; NodeMCU o Wemos D1 mini): los servos van a un **módulo PCA9685**.
   SDA → D2, SCL → D1, VCC → 3V3, GND → GND, y los servos en los canales 0 (base), 1 (brazo), 2 (antebrazo) y
   3 (gripper). Ese orden es un supuesto: si lo enchufaste distinto, cambia `CANALES` en el firmware.
   La fuente de los servos va a la bornera V+ / GND del módulo, con tierra común.
   **Fuente:** 5 V y bastante corriente (con un MG996R en la base y tres MG90S se recomiendan **4 a 5 A**). Un capacitor
   de 470 a 1000 µF en la línea de los servos ayuda. **Nunca** alimentes los servos desde la placa.
   Si no estás seguro de en qué canal quedó cada servo, la primera vez enciende **sin el servo de la pinza**.
   **Con un Arduino Uno o Nano** (sin PCA9685): gripper → D2, brazo → D3, antebrazo → D4, base → D5 (cámbialos en
   la línea `PINES` si son otros).
2. **Subir el firmware**: abre `firmware/eezybot_fw/eezybot_fw.ino` en el Arduino IDE, elige tu placa
   (*NodeMCU 1.0 (ESP-12E Module)*, *LOLIN(WEMOS) D1 R2 & mini*, Uno o Nano) y el puerto, y pulsa **Subir**.
3. Comprueba en **Herramientas → Monitor Serie** (115200 baudios) que aparezca `READY EEZYBOT-FW 0.4`.
   **Cierra el Monitor Serie** después: el puerto solo lo puede usar un programa a la vez.

**Ojo al encender:** los servos saltan de golpe a la posición de reposo (base 90, brazo 90, antebrazo 150, pinza 0).
Deja el brazo cerca de esa pose antes de dar corriente.

## 5. Hacer las pruebas

1. Conecta la placa por USB y haz doble clic en `iniciar.command` (Mac) o `iniciar.bat` (Windows).
2. En el navegador, cuando la **luz testigo** del centro se encienda (encontró la placa), pulsa la tecla grande
   **Conectar**. Si no se enciende, revisa el cable y el driver. Para elegir un puerto a mano: **Otro puerto…**.
3. **Antes que nada, comprueba los canales**: en la pestaña Calibración, mueve cada articulación unos 5° con **Probar**
   y mira que se mueva la que corresponde. Si se mueve otra, detente (hay que cambiar `CANALES` en el
   firmware y volver a subirlo).
4. **Mira hacia dónde gira cada servo** (también con **Probar**, de a poco): brazo de 90 a 100 debería inclinarlo hacia
   atrás; antebrazo de 150 a 160 debería subir la pinza. Si alguno va al revés, hay que cambiar un
   número en el programa.
5. **Calibración**: escribe un ángulo, pulsa **Probar** y mira el brazo. Busca hasta dónde llega cada articulación
   **sin trabarse ni zumbar** y guarda. *Probar* acepta cualquier ángulo de 0 a 180: mientras mueve, no lo frenan ni los
   límites de la articulación ni el del codo. Escribe ángulos a 5-10° del actual.
6. **Pruebas**: la primera vez elige solo **Conexión**, **Límites de seguridad**, **Watchdog** y **Parada de
   emergencia** y pulsa **Ejecutar**. Si las cuatro pasan, pulsa **Elegir todas** y **Ejecutar todas**. Cuando una
   prueba necesite tus ojos, aparece una franja ámbar arriba: responde mirando el brazo.
7. Los resultados quedan en la carpeta `reportes/`. El archivo `reporte.md` de cada corrida sirve para tu entrega.

**Parada de emergencia:** la tecla roja **Paro** (dice «esc»), abajo en la esquina del menú, o la tecla **Esc** del
teclado, sueltan todos los servos al instante (el brazo puede caer por su peso). Para volver: **Reactivar** (el brazo
vuelve de golpe a donde estaba cuando apretaste Paro). Si la paleta de órdenes está abierta, el primer Esc solo la
cierra: usa la tecla roja.

## Si algo falla

| Problema | Qué hacer |
|---|---|
| No aparece la placa | Prueba otro cable USB: muchos solo cargan y no transmiten datos. En Windows, instala el driver CH340 o CP210x (paso 1). |
| "Puerto ocupado" | Cierra el Monitor Serie del Arduino IDE y cualquier otra ventana del banco. |
| Un Nano no acepta el firmware | En el Arduino IDE: Herramientas → Procesador → **ATmega328P (Old Bootloader)**. |
| Dice READY pero los servos no se mueven | Revisa el PCA9685: cables SDA/SCL, que tenga 3V3 y la fuente en V+. El firmware no avisa si el módulo no responde. |
| El brazo se suelta solo o la placa se reinicia | Revisa la fuente (corriente), la tierra común y el capacitor. |
| La ventana negra dice que falta Python | Instala Python (paso 1) y vuelve a abrir `instalar`. |

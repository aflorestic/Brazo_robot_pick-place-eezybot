# Guía para sacar el cable del potenciómetro del servo del antebrazo

Las 7 imágenes son **dibujos hechos con IA, no fotos**. Sirven para entender los pasos, no para copiar posiciones exactas.

- **El paso 7 es para el ESP8266** (NodeMCU o Wemos D1 mini): el cable del medio va por una resistencia de 220 kΩ
  (sirve de 180 a 270 kΩ, nunca menos) a A0, con tierra común. **Con un Arduino UNO** el cable va directo a **A1**, sin
  resistencia, con tierra común.
- En el paso 7, A0 y GND no están donde van en la placa real: guíate por lo impreso en tu placa.
- En el paso 5 la plaquita sale girada respecto del paso 3, y los valores del multímetro son de ejemplo.
- Del potenciómetro del servo **solo se suelda el cable del medio**. Las patas de las orillas ya van conectadas dentro
  del servo: nunca las lleves a la placa.
- Deja la fuente de los servos en 5 V. Antes de conectar el cable a la placa, mide con el multímetro (entre el cable y
  GND) el voltaje máximo girando el servo: tiene que dar 5 V o menos.
- En un módulo ESP-12 suelto (sin placa NodeMCU o D1 mini) A0 aguanta cerca de 1 V: no conectes el cable ahí.

La foto real de referencia es el paso 4 de la guía de Instructables "Using SG90 or MG90 Servo Feedback Modification
for Demonstrations With Arduino". Más detalles en `PARA_ALEX.md`, sección 5.

# Reporte de pruebas · EEZYbotARM MK1

- **Fecha:** 2026-12-11 10:00:37
- **Conexion:** puerto COM3
- **Firmware:** EEZYBOT-FW v0.4
- **Configuracion:** D:\ESIS-2026\ROBOTICA_FIN\BancoEEZYbot_para_Alex_2026-12-10\BancoEEZYbot\config\calibracion.json
- **Modo:** con operador
- **Resultado global:** NO APROBADO (3 PASS · 2 FAIL · 1 ERROR · 0 omitidas)

| Prueba | Veredicto | Duración | Confirmación visual | Detalle |
|---|---|---|---|---|
| Conexión | PASS | 0.5 s | — | Firmware EEZYBOT-FW v0.4, latencia media 6.2 ms |
| Límites de seguridad | PASS | 0.1 s | — | 10 posiciones fuera de rango rechazadas |
| Watchdog | PASS | 1.3 s | — | Se detuvo solo a los 500 ms (configurado: 500 ms) |
| Parada de emergencia | FAIL | 6.7 s | no | El operador respondió que no: ¿La base frenó en seco cuando se envió STOP? |
| Recorrido por articulación | FAIL | 9.5 s | no | El operador respondió que no: ¿BASE recorrió de 0° a 180° sin trabarse, golpear ni zumbar? |
| Ciclos del gripper | ERROR | 49.2 s | — | Cancelada (parada de emergencia o botón Cancelar) |

## Mediciones

- **Conexión:** version_firmware = 0.4, latencia_media_ms = 6.2, latencia_max_ms = 16.0
- **Límites de seguridad:** rechazos = 10
- **Watchdog:** reaccion_ms = 500

El tráfico completo con el Arduino está en `protocolo.log`.

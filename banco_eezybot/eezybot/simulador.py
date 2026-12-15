"""Simulador del firmware para trabajar sin el robot conectado.

Reproduce en Python la misma lógica de firmware/eezybot_fw/eezybot_fw.ino:
los mismos comandos, respuestas, límites, movimiento suave, STOP y
watchdog. Si cambias el firmware, cambia también este archivo.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .conexion import Conexion
from .protocolo import ARTICULACIONES
from .reloj import Reloj

import math

VERSION_FW = "0.4"
LIM_MIN = [0, 30, 80, 0]
LIM_MAX = [180, 140, 180, 60]
HOME = [90, 90, 150, 0]
BRAZO, ANTEBRAZO = 1, 2
CODO = (210, 327)  # rango permitido de ANTEBRAZO + BRAZO (la suma desde el firmware 0.4)
DURACION_MAX_MS = 60000
TICK_MS = 20  # el firmware actualiza los servos cada 20 ms
# Potenciómetros simulados (SENSORS): mV = SENSOR_MV0 + SENSOR_MV_GRADO · ángulo real, por articulación.
# La base sale del barrido de Alex del 9 dic 2026 (ángulo programado); el brazo y el antebrazo, de sus mediciones con
# transportador de esa noche (traspaso/mediciones/sensores_2026-12-09_noche.csv): el brazo baja unos 13,9 mV por grado y
# el antebrazo sube unos 15,9.
SENSOR_MV0 = (578.0, 2718.0, -251.0)
SENSOR_MV_GRADO = (10.19, -13.88, 15.93)
NUM_SENSORES = 3  # BASE, BRAZO y ANTEBRAZO; la pinza no tiene
# El sensor simulado no tiene ruido ni se mezclan los canales: la mediana de 3 lecturas del firmware no cambia nada aquí.

# El servo simulado (solo en el simulador: el firmware maneja servos de verdad). Sigue su orden con un retardo de
# primer orden y se queda corto en un error fijo, como un servo real por la zona muerta y el peso del brazo. Así se
# ve lo que corrige el PID. Son números inventados, no medidos.
SERVO_TAU_S = 0.08
SERVO_VEL_MAX = 300.0  # grados/s
SERVO_SESGO = (-3.0, -4.0, 3.0)

# PID externo: los mismos números que en el firmware.
NUM_PID = 3
PID_CORRECCION_MAX = 15.0
PID_INTEGRAL_MAX = 5.0  # grados·s con Ki = 0
PID_INTEGRAL_MAX_G = 8.0  # grados: lo más que aporta la integral
PID_FILTRO_D = 0.4
SENSOR_BORDE_MV = 20
SENSOR_MAX_MV = 4096
PID_MARGEN = 20.0
PID_LEJOS = 40.0
PID_SALTO = 15.0
PID_SALTO_QUIETO = 5.0  # con la articulación ya llegada
PID_MALAS_MAX = 5  # lecturas imposibles seguidas antes de apagar el PID de esa articulación
PID_ZONA = 0.5  # grados: un error menor no se corrige
PID_CAMINO_MIN = 3  # pasos de 20 ms: tras cambiar la referencia, el PID solo suma lo aprendido mientras el servo va en camino
PID_CAMINO_MAX = 50
PID_QUIETO = 20.0  # grados por segundo medidos: por debajo, el servo ya llegó
PID_ESPERA_MS = 300


@dataclass
class _Movimiento:
    desde: float
    hacia: float
    t0: float
    dur: float


class FirmwareSimulado:
    """Estado interno del Arduino simulado. El tiempo se pasa en milisegundos.

    `sensores`: si tiene el ADS1115 (como el robot con ESP8266). Sin él, SENSORS responde ERR NOSENSOR, como el
    firmware compilado para un Arduino sin USAR_ADS1115.
    """

    def __init__(self, sensores: bool = True):
        self.sensores = sensores
        self.arrancar(0.0)

    def arrancar(self, ahora_ms: float) -> list[str]:
        self.lim_min = list(LIM_MIN)
        self.lim_max = list(LIM_MAX)
        self.home = list(HOME)
        self.codo_min, self.codo_max = CODO
        self.pos = [float(h) for h in HOME]
        self.mov: list[_Movimiento | None] = [None] * 4
        self.siguiendo = [False] * 4
        self.objetivo = [float(h) for h in HOME]
        self.vel = [0.0] * 4
        self.aceleracion = 240.0
        self.t_tick = ahora_ms
        self.detenido = True  # como el firmware 0.3: arranca con los servos sueltos hasta ENABLE
        self.velocidad = 60.0
        self.watchdog_ms = 0
        self.ultimo_cmd = ahora_ms
        self.orden = [float(h) for h in HOME]  # lo último que se mandó a cada servo
        self.real = [h + (SERVO_SESGO[i] if i < NUM_PID else 0.0) for i, h in enumerate(HOME)]
        self.cal: list[tuple[int, int, int, int] | None] = [None] * NUM_PID
        self.pid_on = [False] * NUM_PID
        self.ganancias = [(0.0, 0.0, 0.0)] * NUM_PID
        self.integral = [0.0] * NUM_PID
        self.derivada = [0.0] * NUM_PID
        self.medido_antes = [0.0] * NUM_PID
        self.pid_primero = [True] * NUM_PID
        self.pid_malas = [0] * NUM_PID
        self.ref_antes = [0.0] * NUM_PID
        self.correccion_antes = [0.0] * NUM_PID
        self.pid_camino = [False] * NUM_PID
        self.pid_camino_pasos = [0] * NUM_PID
        self.pid_desde = ahora_ms
        return ["", f"READY EEZYBOT-FW {VERSION_FW}"]  # como el firmware: una línea vacía antes del READY

    # ------------------------------------------------------------ tiempo
    def actualizar(self, ahora_ms: float) -> list[str]:
        eventos = []
        while self.t_tick + TICK_MS <= ahora_ms:  # el seguimiento y el PID avanzan en pasos, igual que el firmware
            self.t_tick += TICK_MS
            for i in range(4):
                if self.siguiendo[i]:
                    antes = self.pos[i]
                    self._paso_seguimiento(i, TICK_MS / 1000)
                    if i in (BRAZO, ANTEBRAZO):
                        self._frenar_en_codo(i, antes)
            self._interpolar(self.t_tick)
            for i in range(4):  # con los servos sueltos no se escribe nada
                if not self.detenido and not self._pid_manda(i, self.t_tick):
                    self.orden[i] = self.pos[i]
            eventos.extend(self._paso_pid(self.t_tick))
            self._paso_servos(TICK_MS / 1000)
        self._interpolar(ahora_ms)
        if self.watchdog_ms > 0 and not self.detenido and ahora_ms - self.ultimo_cmd > self.watchdog_ms:
            self._parar()
            eventos.append("EVT WATCHDOG")
        return eventos

    def _interpolar(self, ahora_ms: float):
        for i, m in enumerate(self.mov):
            if m is None:
                continue
            t = ahora_ms - m.t0
            if t >= m.dur:
                self.pos[i] = m.hacia
                self.mov[i] = None
            else:
                s = t / m.dur
                s = s * s * (3 - 2 * s)
                self.pos[i] = m.desde + (m.hacia - m.desde) * s

    def _paso_servos(self, dt: float):
        """El servo simulado: con los servos sueltos (STOP) el brazo se queda donde está."""
        if self.detenido:
            return
        k = 1 - math.exp(-dt / SERVO_TAU_S)
        paso_max = SERVO_VEL_MAX * dt
        for i in range(NUM_PID):
            cambio = (self.orden[i] + SERVO_SESGO[i] - self.real[i]) * k
            self.real[i] += max(-paso_max, min(paso_max, cambio))
        self.real[3] = self.orden[3]

    # ------------------------------------------------------------ PID externo (ver el firmware)
    def _mv(self, i: int) -> int:
        return int(SENSOR_MV0[i] + SENSOR_MV_GRADO[i] * self.real[i] + 0.5)

    def _a_grados(self, i: int, mv: int) -> float:
        mv1, g1, mv2, g2 = self.cal[i]
        b = (g2 - g1) / (mv2 - mv1)
        return (g1 - b * mv1) + b * mv

    def _pid_manda(self, i: int, ahora: float) -> bool:
        return i < NUM_PID and self.pid_on[i] and not self.detenido and ahora - self.pid_desde >= PID_ESPERA_MS

    def _lectura_posible(self, i: int, ref: float) -> bool:
        mv = self._mv(i)
        if mv < SENSOR_BORDE_MV or mv > SENSOR_MAX_MV - SENSOR_BORDE_MV:
            return False
        medido = self._a_grados(i, mv)
        if medido < self.lim_min[i] - PID_MARGEN or medido > self.lim_max[i] + PID_MARGEN:
            return False
        camino = self.pid_camino[i] or self._ref_cambio(i, ref)
        if not camino and abs(ref - medido) > PID_LEJOS:
            return False
        salto = PID_SALTO if camino else PID_SALTO_QUIETO
        return self.pid_primero[i] or abs(medido - self.medido_antes[i]) <= salto * (self.pid_malas[i] + 1)

    def _ref_cambio(self, i: int, ref: float) -> bool:
        return abs(ref - self.ref_antes[i]) > 0.001

    def _orden_pid(self, i: int, ref: float, medido: float, saltados: int = 0) -> float:
        dt = TICK_MS / 1000
        if self.pid_primero[i]:
            self.pid_primero[i] = False
            self.integral[i] = self.derivada[i] = 0.0
            self.medido_antes[i] = medido
            self.ref_antes[i] = ref
            self.pid_camino[i] = False
            self.correccion_antes[i] = 0.0
        kp, ki, kd = self.ganancias[i]
        self.derivada[i] += PID_FILTRO_D * ((self.medido_antes[i] - medido) / (dt * (saltados + 1)) - self.derivada[i])
        self.medido_antes[i] = medido
        if self._ref_cambio(i, ref):
            self.pid_camino[i], self.pid_camino_pasos[i] = True, 0
        self.ref_antes[i] = ref
        if self.pid_camino[i]:
            self.pid_camino_pasos[i] = min(255, self.pid_camino_pasos[i] + 1)
            n = self.pid_camino_pasos[i]
            if n >= PID_CAMINO_MAX or (n >= PID_CAMINO_MIN and abs(self.derivada[i]) < PID_QUIETO):
                self.pid_camino[i] = False
        error = 0.0
        integral_antes = self.integral[i]
        correccion = ki * self.integral[i]  # en camino, solo lo aprendido
        if not self.pid_camino[i]:
            error = ref - medido
            if abs(error) < PID_ZONA:
                error = 0.0
            limite = PID_INTEGRAL_MAX_G / ki if ki > 0 else PID_INTEGRAL_MAX
            self.integral[i] = max(-limite, min(limite, self.integral[i] + error * dt))
            correccion = kp * error + ki * self.integral[i] + kd * self.derivada[i]
        sin_recorte = ref + correccion
        orden = self._orden_limitada(i, ref, ref + correccion)
        if orden != sin_recorte and (sin_recorte - orden) * error > 0:  # anti-windup
            self.integral[i] = integral_antes
        self.correccion_antes[i] = orden - ref
        return orden

    def _orden_limitada(self, i: int, ref: float, orden: float) -> float:
        """La orden dentro de la corrección máxima, los límites y el codo. La referencia siempre vale."""
        orden = max(ref - PID_CORRECCION_MAX, min(ref + PID_CORRECCION_MAX, orden))
        lo, hi = float(self.lim_min[i]), float(self.lim_max[i])
        if i == BRAZO:
            lo, hi = max(lo, self.codo_min - self.orden[ANTEBRAZO]), min(hi, self.codo_max - self.orden[ANTEBRAZO])
        if i == ANTEBRAZO:
            lo, hi = max(lo, self.codo_min - self.orden[BRAZO]), min(hi, self.codo_max - self.orden[BRAZO])
        lo, hi = min(lo, ref), max(hi, ref)
        return max(lo, min(hi, orden))

    def _paso_pid(self, ahora: float) -> list[str]:
        eventos = []
        for i in range(NUM_PID):
            if not self._pid_manda(i, ahora):
                continue
            if not self._lectura_posible(i, self.pos[i]):
                # Se mantiene la última corrección; tras varias seguidas se apaga ese PID (no se sueltan los servos).
                self.orden[i] = (self.pos[i] if self.pid_primero[i]
                                 else self._orden_limitada(i, self.pos[i], self.pos[i] + self.correccion_antes[i]))
                self.pid_malas[i] += 1
                if self.pid_malas[i] >= PID_MALAS_MAX:  # sin PID: el servo va a la referencia
                    self.orden[i] = self.pos[i]
                    self.pid_on[i] = False
                    eventos.append(f"EVT SENSOR {ARTICULACIONES[i]} {self._mv(i)}")
                continue
            saltados, self.pid_malas[i] = self.pid_malas[i], 0
            self.orden[i] = self._orden_pid(i, self.pos[i], self._a_grados(i, self._mv(i)), saltados)
        if self._pid_manda(BRAZO, ahora):  # el BRAZO se corrigió contra la orden vieja del ANTEBRAZO
            suma = self.orden[BRAZO] + self.orden[ANTEBRAZO]
            exceso = suma - self.codo_min if suma < self.codo_min else (suma - self.codo_max if suma > self.codo_max else 0)
            if exceso:
                b = self.orden[BRAZO] - exceso
                if (b - self.pos[BRAZO]) * (self.orden[BRAZO] - self.pos[BRAZO]) < 0:
                    b = self.pos[BRAZO]
                self.orden[BRAZO] = b
        return eventos

    def _articulacion_con_sensor(self, args) -> int | None:
        i = _articulacion(args[0] if args else None)
        return i if 0 <= i < NUM_PID else None

    def _cmd_cal(self, args, ahora):
        if not self.sensores:
            return "ERR NOSENSOR"
        i = self._articulacion_con_sensor(args)
        if i is None:
            return "ERR ART"
        if len(args) == 1:
            c = self.cal[i]
            return f"CAL {ARTICULACIONES[i]} " + ("NO" if c is None else " ".join(str(v) for v in c))
        v = [_entero(a) for a in args[1:5]]
        if len(args) != 5 or any(x is None for x in v):
            return "ERR ARGS"
        mv1, g1, mv2, g2 = v
        if (not 0 <= mv1 <= SENSOR_MAX_MV or not 0 <= mv2 <= SENSOR_MAX_MV or not 0 <= g1 <= 180 or not 0 <= g2 <= 180
                or abs(mv2 - mv1) < 100 or abs(g2 - g1) < 10):
            return "ERR RANGO"
        self.pid_on[i] = False
        self.cal[i] = (mv1, g1, mv2, g2)
        if not self.detenido:
            self.orden[i] = self.pos[i]
        return "OK"

    def _cmd_pid(self, args, ahora):
        if not self.sensores:
            return "ERR NOSENSOR"
        if args and args[0] == "OFF":
            for i in range(NUM_PID):
                if self.pid_on[i] and not self.detenido:
                    self.orden[i] = self.pos[i]
            self.pid_on = [False] * NUM_PID
            return "OK"
        i = self._articulacion_con_sensor(args)
        if i is None:
            return "ERR ART"
        if len(args) > 1 and args[1] == "OFF":
            if self.pid_on[i] and not self.detenido:
                self.orden[i] = self.pos[i]
            self.pid_on[i] = False
            return "OK"
        g = [_decimal(a) for a in args[1:4]]
        if len(args) != 4 or any(x is None for x in g):
            return "ERR ARGS"
        if not (0 <= g[0] <= 5 and 0 <= g[1] <= 5 and 0 <= g[2] <= 0.5):
            return "ERR RANGO"
        if self.cal[i] is None:
            return "ERR NOCAL"
        if self.detenido:
            return "ERR STOPPED"
        self.pid_primero[i] = True
        self.pid_malas[i] = 0
        self.ref_antes[i], self.pid_camino[i] = self.pos[i], False
        if ahora - self.pid_desde >= PID_ESPERA_MS and not self._lectura_posible(i, self.pos[i]):
            return f"ERR SENSOR {ARTICULACIONES[i]} {self._mv(i)}"
        self.ganancias[i] = (g[0], g[1], g[2])
        self.pid_on[i] = True
        return "OK"

    def _cmd_pidstat(self, args, ahora):
        if not self.sensores:
            return "ERR NOSENSOR"
        encendidos = "".join("1" if on else "0" for on in self.pid_on)
        refs = " ".join(f"{p:.1f}" for p in self.pos[:NUM_PID])
        medidos = " ".join("NA" if self.cal[i] is None else f"{self._a_grados(i, self._mv(i)):.1f}" for i in range(NUM_PID))
        ordenes = " ".join(f"{o:.1f}" for o in self.orden[:NUM_PID])
        return f"PIDS {encendidos} {refs} {medidos} {ordenes}"

    # ------------------------------------------------------------ comandos
    def procesar(self, linea: str, ahora_ms: float) -> list[str]:
        salida = self.actualizar(ahora_ms)
        if len(linea) > 63:
            return salida + ["ERR LINEA_LARGA"]
        partes = linea.strip().upper().split()
        if not partes:
            return salida
        self.ultimo_cmd = ahora_ms
        cmd, args = partes[0], partes[1:]
        manejador = getattr(self, f"_cmd_{cmd.lower()}", None)
        respuesta = manejador(args, ahora_ms) if manejador else "ERR CMD"
        return salida + [respuesta]

    def _cmd_ping(self, args, ahora):
        return "PONG"

    def _cmd_info(self, args, ahora):
        return f"OK EEZYBOT-FW {VERSION_FW} J=4"

    def _cmd_status(self, args, ahora):
        pos = " ".join(str(int(p + 0.5)) for p in self.pos)
        moviendo = any(m is not None for m in self.mov) or any(self.siguiendo)
        return f"POS {pos} MOV {int(moviendo)} STOP {int(self.detenido)}"

    def _cmd_sensors(self, args, ahora):
        # Mide aunque los servos estén sueltos (después de STOP), igual que el firmware.
        if not self.sensores:
            return "ERR NOSENSOR"
        return "SENS " + " ".join(str(self._mv(i)) for i in range(NUM_SENSORES))

    def _cmd_stop(self, args, ahora):
        self._parar()
        return "OK STOP"

    def _cmd_enable(self, args, ahora):
        if self.detenido:
            self.detenido = False
            self.orden = list(self.pos)
            self.pid_desde = ahora
        return "OK"

    def _cmd_move(self, args, ahora):
        i = _articulacion(args[0] if args else None)
        if i < 0:
            return "ERR ART"
        grados = _entero(args[1] if len(args) > 1 else None)
        ok, ms = _duracion(args[2] if len(args) > 2 else None)
        if grados is None or not ok:
            return "ERR ARGS"
        if self.detenido:
            return "ERR STOPPED"
        if not self.lim_min[i] <= grados <= self.lim_max[i]:
            return self._error_limite(i)
        if not self._codo_permite_mover(i, grados):
            return self._error_codo()
        self._iniciar(i, grados, ms if ms >= 0 else self._duracion_para(i, grados), ahora)
        return "OK"

    def _cmd_moveall(self, args, ahora):
        grados = [_entero(args[i] if len(args) > i else None) for i in range(4)]
        if any(g is None for g in grados):
            return "ERR ARGS"
        ok, ms = _duracion(args[4] if len(args) > 4 else None)
        if not ok:
            return "ERR ARGS"
        if self.detenido:
            return "ERR STOPPED"
        for i, g in enumerate(grados):
            if not self.lim_min[i] <= g <= self.lim_max[i]:
                return self._error_limite(i)
        if not self._codo_permite(grados[BRAZO], grados[ANTEBRAZO]):
            return self._error_codo()
        dur = ms if ms >= 0 else max(self._duracion_para(i, g) for i, g in enumerate(grados))
        for i, g in enumerate(grados):
            self._iniciar(i, g, dur, ahora)
        return "OK"

    def _cmd_track(self, args, ahora):
        if len(args) != 4:
            return "ERR ARGS"
        grados = [_entero(a) for a in args]
        if any(g is None for g in grados):
            return "ERR ARGS"
        if self.detenido:
            return "ERR STOPPED"
        for i, g in enumerate(grados):
            if not self.lim_min[i] <= g <= self.lim_max[i]:
                return self._error_limite(i)
        if not self._codo_permite(grados[BRAZO], grados[ANTEBRAZO]):
            return self._error_codo()
        for i, g in enumerate(grados):
            if self.mov[i] is not None:
                self.mov[i] = None
                self.vel[i] = 0.0
            self.objetivo[i] = float(g)
            if self.objetivo[i] != self.pos[i] or self.vel[i] != 0:
                self.siguiendo[i] = True
        return "OK"

    def _cmd_accel(self, args, ahora):
        a = _entero(args[0] if args else None)
        if a is None:
            return "ERR ARGS"
        if not 10 <= a <= 5000:
            return "ERR RANGO"
        self.aceleracion = float(a)
        return "OK"

    def _cmd_grip(self, args, ahora):
        if not args:
            return "ERR ARGS"
        ok, ms = _duracion(args[1] if len(args) > 1 else None)
        if not ok:
            return "ERR ARGS"
        if args[0] == "OPEN":
            destino = self.lim_max[3]
        elif args[0] == "CLOSE":
            destino = self.lim_min[3]
        else:
            return "ERR ARGS"
        if self.detenido:
            return "ERR STOPPED"
        self._iniciar(3, destino, ms if ms >= 0 else self._duracion_para(3, destino), ahora)
        return "OK"

    def _cmd_home(self, args, ahora):
        ok, ms = _duracion(args[0] if args else None)
        if not ok:
            return "ERR ARGS"
        if self.detenido:
            return "ERR STOPPED"
        if not self._codo_permite(self.home[BRAZO], self.home[ANTEBRAZO]):
            return self._error_codo()
        dur = ms if ms >= 0 else max(self._duracion_para(i, h) for i, h in enumerate(self.home))
        for i, h in enumerate(self.home):
            self._iniciar(i, h, dur, ahora)
        return "OK"

    def _cmd_speed(self, args, ahora):
        v = _entero(args[0] if args else None)
        if v is None:
            return "ERR ARGS"
        if not 1 <= v <= 360:
            return "ERR RANGO"
        self.velocidad = float(v)
        return "OK"

    def _limites_codo(self, args):
        if not args:
            return f"LIM CODO {self.codo_min} {self.codo_max}"
        mn, mx = _entero(args[0]), _entero(args[1] if len(args) > 1 else None)
        if mn is None or mx is None:
            return "ERR ARGS"
        if mn < 0 or mx > 360 or mn >= mx:
            return "ERR RANGO"
        self.codo_min, self.codo_max = mn, mx
        return "OK"

    def _cmd_limits(self, args, ahora):
        if args and args[0] == "CODO":
            return self._limites_codo(args[1:])
        i = _articulacion(args[0] if args else None)
        if i < 0:
            return "ERR ART"
        if len(args) == 1:
            return f"LIM {ARTICULACIONES[i]} {self.lim_min[i]} {self.lim_max[i]} {self.home[i]}"
        mn = _entero(args[1])
        mx = _entero(args[2] if len(args) > 2 else None)
        if mn is None or mx is None:
            return "ERR ARGS"
        if len(args) > 3:
            hm = _entero(args[3])
            if hm is None:
                return "ERR ARGS"
        else:
            hm = min(max(self.home[i], mn), mx)
        if mn < 0 or mx > 180 or mn >= mx or not mn <= hm <= mx:
            return "ERR RANGO"
        self.lim_min[i], self.lim_max[i], self.home[i] = mn, mx, hm
        return "OK"

    def _cmd_watchdog(self, args, ahora):
        ms = _entero(args[0] if args else None)
        if ms is None:
            return "ERR ARGS"
        if ms != 0 and not 100 <= ms <= 60000:
            return "ERR RANGO"
        self.watchdog_ms = ms
        self.ultimo_cmd = ahora
        return "OK"

    # ------------------------------------------------------------ ayuda
    def _parar(self):
        self.pid_on = [False] * NUM_PID
        self.mov = [None] * 4
        self.siguiendo = [False] * 4
        self.vel = [0.0] * 4
        self.detenido = True

    def _paso_seguimiento(self, i: int, dt: float):
        """Copia de pasoSeguimiento() del firmware: perfil trapezoidal."""
        d = self.objetivo[i] - self.pos[i]
        if abs(d) < 0.05 and abs(self.vel[i]) < 2.0:
            self.pos[i], self.vel[i], self.siguiendo[i] = self.objetivo[i], 0.0, False
            return
        v_deseada = min((2 * self.aceleracion * abs(d)) ** 0.5, self.velocidad)
        if d < 0:
            v_deseada = -v_deseada
        max_cambio = self.aceleracion * dt
        self.vel[i] += max(-max_cambio, min(max_cambio, v_deseada - self.vel[i]))
        self.pos[i] += self.vel[i] * dt
        resto = self.objetivo[i] - self.pos[i]
        if (d > 0 and resto <= 0) or (d < 0 and resto >= 0):
            self.pos[i], self.vel[i], self.siguiendo[i] = self.objetivo[i], 0.0, False

    # El codo: ver codoPermite(), codoPermiteMover() y frenarEnCodo() en el firmware.
    def _destino(self, i: int) -> float:
        if self.mov[i] is not None:
            return self.mov[i].hacia
        return self.objetivo[i] if self.siguiendo[i] else self.pos[i]

    def _codo_permite(self, brazo: float, antebrazo: float) -> bool:
        d = antebrazo + brazo
        hoy = int(self.pos[ANTEBRAZO] + 0.5) + int(self.pos[BRAZO] + 0.5)
        if d < self.codo_min:
            return d >= hoy
        if d > self.codo_max:
            return d <= hoy
        return True

    def _codo_permite_mover(self, i: int, grados: float) -> bool:
        if i == BRAZO:
            return self._codo_permite(grados, self.pos[ANTEBRAZO]) and self._codo_permite(grados, self._destino(ANTEBRAZO))
        if i == ANTEBRAZO:
            return self._codo_permite(self.pos[BRAZO], grados) and self._codo_permite(self._destino(BRAZO), grados)
        return True

    def _frenar_en_codo(self, i: int, antes: float):
        otra = ANTEBRAZO if i == BRAZO else BRAZO
        d = self.pos[ANTEBRAZO] + self.pos[BRAZO]
        d_antes = antes + self.pos[otra]
        cerrando = d < self.codo_min and d < d_antes
        if cerrando:
            tope = min(d_antes, self.codo_min)
        elif d > self.codo_max and d > d_antes:
            tope = max(d_antes, self.codo_max)
        else:
            return
        self.pos[i] = tope - self.pos[otra]
        falta = self._destino(otra) - self.pos[otra]
        # Cerrando (la suma quedó corta) hace lugar que la otra suba; abriendo, que baje.
        self.siguiendo[i] = falta > 0 if cerrando else falta < 0
        self.vel[i] = self.vel[otra] if self.siguiendo[i] else 0.0

    def _duracion_para(self, i: int, hacia: float) -> float:
        return float(int(abs(hacia - self.pos[i]) / self.velocidad * 1000 + 0.5))

    def _iniciar(self, i: int, hacia: float, dur: float, ahora: float):
        self.siguiendo[i] = False
        self.vel[i] = 0.0
        if dur == 0 or hacia == self.pos[i]:
            self.pos[i] = float(hacia)
            self.mov[i] = None
            if not self._pid_manda(i, ahora):  # el firmware lo escribe en el momento
                self.orden[i] = float(hacia)
        else:
            self.mov[i] = _Movimiento(self.pos[i], float(hacia), ahora, dur)

    def _error_limite(self, i: int) -> str:
        return f"ERR LIMIT {ARTICULACIONES[i]} {self.lim_min[i]} {self.lim_max[i]}"

    def _error_codo(self) -> str:
        return f"ERR LIMIT CODO {self.codo_min} {self.codo_max}"


def _entero(s: str | None) -> int | None:
    if s is None:
        return None
    try:
        return int(s, 10)
    except ValueError:
        return None


def _decimal(s: str | None) -> float | None:
    if s is None:
        return None
    try:
        return float(s)  # NAN e INF pasan, como con strtod, y los rechaza el rango
    except ValueError:
        return None


def _articulacion(s: str | None) -> int:
    if s is None:
        return -1
    if s in ARTICULACIONES:
        return ARTICULACIONES.index(s)
    n = _entero(s)
    return n if n is not None and 0 <= n < 4 else -1


def _duracion(s: str | None) -> tuple[bool, int]:
    if s is None:
        return True, -1
    n = _entero(s)
    if n is None or not 0 <= n <= DURACION_MAX_MS:
        return False, -1
    return True, n


class ConexionSimulada(Conexion):
    """Se comporta como el puerto serie, pero contesta el firmware simulado.

    escala: cuántas veces más rápido corre el tiempo (1 = tiempo real).
    reinicio_cada: simula un reinicio del Arduino (caída de voltaje) cada N
    comandos, para probar que el banco de pruebas lo detecta.
    """

    def __init__(self, escala: float = 1.0, reinicio_cada: int | None = None):
        self.reloj = Reloj(escala)
        self.firmware = FirmwareSimulado()
        self.reinicio_cada = reinicio_cada
        self._comandos = 0
        self._cola: deque[str] = deque()
        self._abierta = False

    @property
    def descripcion(self) -> str:
        return "simulador" if self.reloj.escala == 1 else f"simulador (x{self.reloj.escala:g})"

    def _ms(self) -> float:
        return self.reloj.ahora() * 1000

    def abrir(self) -> None:
        # Igual que un Arduino Uno/Nano: abrir el puerto lo reinicia.
        self._cola.clear()
        self._cola.extend(self.firmware.arrancar(self._ms()))
        self._abierta = True

    def cerrar(self) -> None:
        self._abierta = False

    def reiniciar(self) -> None:
        """Simula que el Arduino se reinició solo."""
        self._cola.extend(self.firmware.arrancar(self._ms()))

    def escribir_linea(self, linea: str) -> None:
        if not self._abierta:
            raise RuntimeError("La conexión no está abierta")
        self._comandos += 1
        if self.reinicio_cada and self._comandos % self.reinicio_cada == 0:
            self.reiniciar()  # el comando se pierde, como en un reinicio real
            return
        self._cola.extend(self.firmware.procesar(linea, self._ms()))

    def leer_linea(self, timeout: float) -> str | None:
        limite = self.reloj.ahora() + timeout
        while True:
            self._cola.extend(self.firmware.actualizar(self._ms()))
            if self._cola:
                return self._cola.popleft()
            if self.reloj.ahora() >= limite:
                return None
            self.reloj.dormir(min(0.01, max(0.0, limite - self.reloj.ahora())))

    def descartar_entrada(self) -> None:
        self._cola.clear()

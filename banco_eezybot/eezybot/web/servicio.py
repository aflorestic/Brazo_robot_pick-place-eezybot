"""Estado compartido de la interfaz web: el brazo, las pruebas en curso y los eventos.

El servidor HTTP atiende varias peticiones a la vez (cada una en su hilo),
pero el puerto serie solo admite una conversación: todo pasa por un candado.
"""
from __future__ import annotations

import dataclasses
import json
import math
import queue
import threading
import time
from pathlib import Path

from .. import banco, cinematica
from .. import pid as pid_externo
from ..brazo import Brazo
from ..conexion import ConexionSerie, detectar_arduino, listar_puertos
from ..config import ErrorConfig, cargar, guardar_articulaciones
from ..protocolo import (ARTICULACIONES, ErrorComando, ErrorRobot, es_ready, normalizar_articulacion, parsear_estado,
                         parsear_sensores)
from ..simulador import ConexionSimulada

INTERVALO_ESTADO_S = 0.1   # 10 veces por segundo: el 3D y las gráficas se ven fluidos
WATCHDOG_WEB_MS = 2000      # si el servidor se cuelga, el brazo se suelta solo
VELOCIDAD_PRUEBA_GS = 30    # calibración: movimientos lentos


class Ocupado(Exception):
    """Hay una corrida de pruebas en curso."""


class BrazoCompartido(Brazo):
    """Brazo cuyo puerto se usa de a un hilo por vez."""

    def __init__(self, *args, candado: threading.RLock, **kwargs):
        super().__init__(*args, **kwargs)
        self._candado = candado

    def comando(self, linea, timeout=1.0):
        with self._candado:
            return super().comando(linea, timeout)

    def escuchar(self, segundos):
        with self._candado:
            return super().escuchar(segundos)


class Difusor:
    """Reparte eventos a todas las pestañas del navegador conectadas."""

    def __init__(self):
        self._colas: list[queue.Queue] = []
        self._candado = threading.Lock()

    def suscribir(self) -> queue.Queue:
        cola: queue.Queue = queue.Queue(maxsize=500)
        with self._candado:
            self._colas.append(cola)
        return cola

    def desuscribir(self, cola: queue.Queue) -> None:
        with self._candado:
            if cola in self._colas:
                self._colas.remove(cola)

    def emitir(self, tipo: str, **datos) -> None:
        mensaje = json.dumps({"tipo": tipo, **datos}, ensure_ascii=False)
        with self._candado:
            for cola in self._colas:
                try:
                    cola.put_nowait(mensaje)
                except queue.Full:
                    pass  # una pestaña dormida no debe frenar al resto


class OperadorWeb(banco.Operador):
    """Las preguntas del banco aparecen en la página y esperan la respuesta."""

    interactivo = True

    def __init__(self, difusor: Difusor):
        self._difusor = difusor
        self._respuesta: queue.Queue = queue.Queue()
        self.pregunta_actual: dict | None = None
        self.cancelado = threading.Event()

    def _preguntar(self, tipo: str, texto: str):
        self.pregunta_actual = {"tipo": tipo, "texto": texto}
        self._difusor.emitir("pregunta", pregunta=self.pregunta_actual)
        try:
            while True:
                if self.cancelado.is_set():
                    raise banco.Cancelada()
                try:
                    return self._respuesta.get(timeout=0.2)
                except queue.Empty:
                    continue
        finally:
            self.pregunta_actual = None
            self._difusor.emitir("pregunta", pregunta=None)

    def responder(self, valor) -> None:
        self._respuesta.put(valor)

    def avisar(self, mensaje: str) -> None:
        self._difusor.emitir("aviso", texto=mensaje)

    def pausa(self, mensaje: str) -> None:
        self._preguntar("pausa", mensaje)

    def confirmar(self, pregunta: str) -> bool | None:
        return bool(self._preguntar("confirmar", pregunta))

    def pedir_numero(self, pregunta: str) -> float | None:
        return float(self._preguntar("numero", pregunta))


class Servicio:
    def __init__(self, ruta_config: str | Path | None = None, ruta_pid: str | Path | None = None):
        self.ruta_config = ruta_config
        if ruta_pid is None and ruta_config is not None:
            ruta_pid = Path(ruta_config).with_name("pid.json")   # junto a la calibración que se use
        self.ajuste_pid = pid_externo.cargar(ruta_pid)
        self.con_pid = False                   # firmware 0.3 o más nuevo con el ADS1115
        self.estado_pid: dict | None = None    # lo último de PIDSTAT
        self.ensayo_pid: dict | None = None    # el ensayo con y sin PID en curso
        self.barrido_pid: dict | None = None   # el barrido automático de calibración en curso
        self.ultimo_barrido: dict | None = None
        self.correcciones: dict[str, dict] = {}   # por articulación: lo que corrió el transportador
        self._puntos_pid: dict[str, dict[int, tuple[int, int]]] = {}
        self.config = cargar(ruta_config)
        self.difusor = Difusor()
        self._candado = threading.RLock()
        self._candado_tareas = threading.Lock()   # que dos pedidos no arranquen dos tareas a la vez
        self._local = threading.local()
        self.brazo: BrazoCompartido | None = None
        self.estado: dict | None = None
        self.sensores: dict | None = None      # mV de los potenciómetros (SENSORS), si la placa tiene el ADS1115
        self.con_sensores = False
        self.corrida: dict | None = None
        self._operador: OperadorWeb | None = None
        self._sesion: banco.Sesion | None = None
        self.metricas = {"latencia_ms": None, "conectado_desde": None}
        self._vivo = True
        self._hilo_estado = threading.Thread(target=self._vigilar, daemon=True, name="estado")
        self._hilo_estado.start()

    # ------------------------------------------------------------ registro
    def _registrar(self, t: float, direccion: str, linea: str) -> None:
        if linea.startswith("POS "):
            try:
                self._publicar_estado(parsear_estado(linea))
            except ErrorRobot:
                pass
        elif linea.startswith("SENS "):
            try:
                self._publicar_sensores(parsear_sensores(linea))
            except ErrorRobot:
                pass
        elif linea.startswith("PIDS "):
            try:
                nuevo = pid_externo.parsear_pidstat(linea).json()
            except ErrorRobot:
                nuevo = None
            if nuevo is not None and nuevo != self.estado_pid:
                self.estado_pid = nuevo
                if self.ensayo_pid is None:   # durante el ensayo van las muestras
                    self.difusor.emitir("pid", estado=nuevo)
        if self._sesion is not None:
            self._sesion.registrar(t, direccion, linea)
        if not getattr(self._local, "silencio", False):
            self.difusor.emitir("linea", t=round(t, 3), dir=direccion, texto=linea)

    def _publicar_estado(self, estado) -> None:
        nuevo = {"posiciones": estado.posiciones, "moviendo": estado.moviendo, "detenido": estado.detenido}
        if nuevo != self.estado:
            self.estado = nuevo
            self.difusor.emitir("estado", **nuevo)

    def _publicar_sensores(self, sensores: dict) -> None:
        if sensores != self.sensores:
            self.sensores = sensores
            self.difusor.emitir("sensores", sensores=sensores)

    def _vigilar(self) -> None:
        """Consulta STATUS seguido: mantiene la vista al día y alimenta el watchdog."""
        vueltas = 0
        while self._vivo:
            time.sleep(INTERVALO_ESTADO_S)
            brazo = self.brazo
            if brazo is None or self.corrida is not None or self.ensayo_pid is not None or self.barrido_pid is not None:
                continue
            self._local.silencio = True
            try:
                t0 = time.perf_counter()
                brazo.estado()
                ms = (time.perf_counter() - t0) * 1000
                if self.con_sensores:
                    brazo.sensores()   # la respuesta SENS se publica en _registrar
                if self.con_pid:
                    brazo.comando("PIDSTAT")   # y la PIDS también
                previa = self.metricas["latencia_ms"]
                self.metricas["latencia_ms"] = round(ms if previa is None else previa * 0.8 + ms * 0.2, 2)
                vueltas += 1
                if vueltas % 10 == 0:
                    self.difusor.emitir("metricas", **self.metricas)
                self._repartir_eventos(brazo)
            except ErrorRobot as e:
                self.difusor.emitir("aviso", texto=f"El robot no responde: {e}")
            except Exception:
                pass
            finally:
                self._local.silencio = False

    def _repartir_eventos(self, brazo) -> None:
        eventos, brazo.eventos = brazo.eventos, []   # un evento que llega mientras tanto queda para la próxima vuelta
        for _, evento in eventos:
            self.difusor.emitir("linea", t=round(brazo.reloj.ahora(), 3), dir="<", texto=evento)
            if es_ready(evento):
                self._tras_reinicio(brazo)
            elif evento.startswith("EVT SENSOR"):
                partes = evento.split()
                cual = partes[2] if len(partes) > 2 else "?"
                self.difusor.emitir("aviso", texto=f"El sensor de {cual} dio lecturas imposibles: la placa apagó su PID y "
                                                   "el brazo sigue sin corregir. Revisa la calibración (y el cable).")
            elif evento.startswith("EVT WATCHDOG"):
                self.difusor.emitir("aviso", texto="La placa soltó los servos porque dejó de recibir órdenes (watchdog). "
                                                   "Pulsa Reactivar.")

    def _tras_reinicio(self, brazo) -> None:
        self.difusor.emitir("aviso", texto="La placa se reinició (¿bajó la fuente?): los servos quedaron sueltos y el PID "
                                           "apagado. Vuelvo a enviar la calibración; pulsa Reactivar para seguir.")
        pasos = [("los límites", brazo.aplicar_config), ("el watchdog", lambda: brazo.watchdog(WATCHDOG_WEB_MS))]
        if self.con_pid:
            pasos.append(("la calibración de los sensores", lambda: pid_externo.aplicar(brazo, self.ajuste_pid)))
        for nombre, paso in pasos:
            try:
                paso()
            except ErrorRobot as e:
                self.difusor.emitir("aviso", texto=f"No pude volver a enviar {nombre} tras el reinicio ({e}): "
                                                   "desconecta y vuelve a conectar.")

    # ------------------------------------------------------------ conexión
    def resumen(self) -> dict:
        brazo = self.brazo
        return {
            "conectado": brazo is not None,
            "conexion": brazo.conexion.descripcion if brazo else None,
            "simulado": isinstance(brazo.conexion, ConexionSimulada) if brazo else False,
            "firmware": brazo.info if brazo else None,
            "estado": self.estado,
            "sensores": self.sensores if self.con_sensores else None,
            "con_sensores": self.con_sensores,
            "articulaciones": self.articulaciones(),
            "codo": {"min": self.config.codo.min, "max": self.config.codo.max},
            "corrida": self.corrida,
            "con_pid": self.con_pid,
            "pregunta": self._operador.pregunta_actual if self._operador else None,
            "metricas": self.metricas,
        }

    def articulaciones(self) -> dict:
        return {a: {"min": l.min, "max": l.max, "home": l.home} for a, l in self.config.articulaciones.items()}

    def puertos(self) -> dict:
        try:
            lista = [{"dispositivo": d, "descripcion": desc} for d, desc in listar_puertos()]
            sugerido = detectar_arduino()
        except ImportError:
            lista, sugerido = [], None
        return {"puertos": lista, "sugerido": sugerido}

    def conectar(self, modo: str, puerto: str | None = None) -> dict:
        self.desconectar()
        if modo == "sim":
            conexion = ConexionSimulada()
        else:
            puerto = puerto or self.config.puerto or detectar_arduino()
            if not puerto:
                raise ValueError("No encontré un Arduino. Revisa el cable o elige el puerto a mano.")
            conexion = ConexionSerie(puerto)
        brazo = BrazoCompartido(conexion, self.config, self._registrar, candado=self._candado)
        try:
            brazo.conectar()
            brazo.watchdog(WATCHDOG_WEB_MS)
            self._publicar_estado(brazo.estado())
            try:
                self.con_sensores = brazo.sensores() is not None
            except ErrorRobot:   # firmware anterior a SENSORS: se sigue sin sensores
                self.con_sensores = False
            self.con_pid = self.con_sensores and pid_externo.firmware_con_pid(brazo.info)
            if self.con_pid:
                brazo.comando("PID OFF")   # el ESP8266 puede no reiniciarse al abrir el puerto
                pid_externo.aplicar(brazo, self.ajuste_pid)
        except ErrorRobot:
            brazo.cerrar()
            raise
        except Exception as e:
            brazo.cerrar()
            raise ValueError(f"No se pudo abrir {conexion.descripcion}: {e}") from None
        self.brazo = brazo
        self.metricas = {"latencia_ms": None, "conectado_desde": time.time()}
        self.difusor.emitir("conexion", **self.resumen())
        if brazo.sin_codo:
            self.difusor.emitir("aviso", texto="El Arduino tiene un firmware anterior, que no evita los choques del codo. Vuelve a subirlo.")
        return self.resumen()

    def desconectar(self) -> None:
        if self.corrida is not None:
            raise Ocupado("Hay pruebas en curso: cancélalas antes de desconectar")
        if self.ensayo_pid is not None or self.barrido_pid is not None:
            raise Ocupado("Hay un ensayo o un barrido del PID en curso: cancélalo (o usa el PARO) antes de desconectar")
        brazo, self.brazo = self.brazo, None
        if brazo is not None:
            with self._candado:
                if self.con_pid:   # el ESP8266 no se reinicia al cerrar el puerto: que no quede corrigiendo solo
                    try:
                        brazo.comando("PID OFF")
                    except ErrorRobot:
                        pass
                try:
                    brazo.watchdog(0)
                except ErrorRobot:
                    pass
                brazo.cerrar()
            self.estado = None
            self.sensores, self.con_sensores = None, False
            self.con_pid, self.estado_pid = False, None
            self._puntos_pid.clear()   # un punto tomado con otra conexión no se mezcla con los de esta
            self.metricas = {"latencia_ms": None, "conectado_desde": None}
            self.difusor.emitir("conexion", **self.resumen())

    def cerrar(self) -> None:
        self._vivo = False
        if self._operador:
            self._operador.cancelado.set()
        try:
            self.corrida = None
            self.pid_cancelar()
            self.ensayo_pid = self.barrido_pid = None
            self.desconectar()
        except Exception:
            pass

    # ------------------------------------------------------------ mando
    def _brazo_libre(self, para_mover: bool = False) -> BrazoCompartido:
        if self.brazo is None:
            raise ValueError("Primero conecta el robot o el simulador")
        if self.corrida is not None:
            raise Ocupado("Hay pruebas en curso")
        if self.ensayo_pid is not None:
            raise Ocupado("Hay un ensayo del PID en curso")
        if self.barrido_pid is not None:
            raise Ocupado("Hay un barrido de calibración en curso")
        if para_mover and self.estado and self.estado["detenido"]:
            raise ValueError("El brazo está detenido: pulsa Reactivar antes de moverlo")
        return self.brazo

    def mover(self, pose: dict[str, int], ms: int | None = None) -> None:
        self._brazo_libre(para_mover=True).mover_varias({normalizar_articulacion(a): int(g) for a, g in pose.items()}, ms, esperar=False)

    def seguir(self, pose: dict[str, int]) -> None:
        """Movimiento en vivo (arrastrar controles): el firmware persigue la pose suavemente."""
        self._brazo_libre(para_mover=True).seguir({normalizar_articulacion(a): int(g) for a, g in pose.items()})

    def gripper(self, abrir: bool) -> None:
        self._brazo_libre(para_mover=True).gripper(abrir, esperar=False)

    def home(self) -> None:
        self._brazo_libre(para_mover=True).home(esperar=False)

    def velocidad(self, grados_s: int) -> None:
        self._brazo_libre().velocidad(grados_s)

    def aceleracion(self, grados_s2: int) -> None:
        self._brazo_libre().aceleracion(grados_s2)

    def habilitar(self) -> None:
        brazo = self._brazo_libre()
        brazo.habilitar()
        brazo.watchdog(WATCHDOG_WEB_MS)
        # Al momento, sin esperar la próxima consulta: lo siguiente que se pida puede ser mover.
        self._publicar_estado(brazo.estado())

    def parar(self) -> None:
        """Parada de emergencia: siempre se permite, incluso durante las pruebas."""
        if self.brazo is None:
            raise ValueError("No hay robot conectado")
        if self.corrida is not None:
            self.corrida["cancelando"] = True
            if self._operador:
                self._operador.cancelado.set()
        if self.ensayo_pid is not None:
            self.ensayo_pid["cancelando"] = True
        if self.barrido_pid is not None:
            self.barrido_pid["cancelando"] = True
        self.brazo.parar()

    def comando(self, linea: str) -> str:
        brazo = self._brazo_libre()
        try:
            return brazo.comando(linea)
        except ErrorComando as e:
            return e.linea

    # ------------------------------------------------------------ cinemática
    def directa(self, pose: dict) -> dict:
        """Dónde queda la pinza con esos ángulos (no hace falta tener el robot conectado)."""
        if not isinstance(pose, dict):
            raise ValueError("Se esperaba una pose: ángulos de BASE, BRAZO y ANTEBRAZO")
        # directa() revisa que cada ángulo sea un número finito (NaN no se puede mandar en JSON).
        punto = cinematica.directa({normalizar_articulacion(a): g for a, g in pose.items()})
        return _punto_json(punto)

    def inversa(self, x: float, y: float, z: float) -> dict:
        """Ángulos para llevar la pinza a (x, y, z) mm, sin mover nada. FueraDeAlcance es un ValueError: 400."""
        actual = self.estado["posiciones"] if self.estado else None
        return _solucion_json(cinematica.inversa(x, y, z, self.config, actual=actual))

    def ir(self, x: float, y: float, z: float, ms: int | None = None) -> dict:
        """Lleva la pinza a (x, y, z) mm: cinemática inversa y MOVEALL, sin esperar a que llegue."""
        self._brazo_libre(para_mover=True)
        solucion = self.inversa(x, y, z)
        self.mover(solucion["pose"], ms)
        return solucion

    # ------------------------------------------------------------ calibración
    def probar_calibracion(self, articulacion: str, grados: int) -> None:
        """Mueve lento una articulación a un ángulo, aunque esté fuera de los límites actuales."""
        brazo = self._brazo_libre(para_mover=True)
        art = normalizar_articulacion(articulacion)
        if not 0 <= grados <= 180:
            raise ValueError("El ángulo debe estar entre 0 y 180°")
        lim = self.config.articulaciones[art]
        with self._candado:
            actual = brazo.estado().posiciones[art]
            ms = int(abs(grados - actual) / VELOCIDAD_PRUEBA_GS * 1000)
            brazo.comando(f"LIMITS {art} 0 180 {lim.home}")
            try:
                if not brazo.sin_codo:
                    brazo.comando("LIMITS CODO 0 360")
                brazo.comando(f"MOVE {art} {grados} {ms}")
            finally:
                brazo.comando(f"LIMITS {art} {lim.min} {lim.max} {lim.home}")
                if not brazo.sin_codo:
                    brazo.comando(f"LIMITS CODO {self.config.codo.min} {self.config.codo.max}")

    def guardar_calibracion(self, articulaciones: dict) -> dict:
        if self.corrida is not None:
            raise Ocupado("Hay pruebas en curso")
        datos = {}
        for art in ARTICULACIONES:
            a = articulaciones.get(art)
            if a is None:
                raise ValueError(f"Falta {art}")
            datos[art] = {"min": int(a["min"]), "max": int(a["max"]), "home": int(a["home"])}
        guardar_articulaciones(self.config.ruta, datos)  # valida y escribe el JSON
        self.config = cargar(self.config.ruta)
        if self.brazo is not None:
            self.brazo.config = self.config
            self.brazo.aplicar_config()
        self.difusor.emitir("calibracion", articulaciones=self.articulaciones())
        return self.articulaciones()

    # ------------------------------------------------------------ PID externo
    def pid_resumen(self) -> dict:
        return {
            "disponible": self.con_pid,
            "ajuste": self.ajuste_pid.json(),
            "puntos": {a: {str(n): list(p) for n, p in pts.items()} for a, pts in self._puntos_pid.items()},
            "estado": self.estado_pid,
            "ensayo": self.ensayo_pid and {k: v for k, v in self.ensayo_pid.items() if k != "cancelando"},
            "barrido": self.barrido_pid and {k: v for k, v in self.barrido_pid.items() if k != "cancelando"},
            "ultimo_barrido": self.ultimo_barrido,
            "correcciones": self.correcciones,
        }

    def _brazo_pid(self) -> BrazoCompartido:
        brazo = self._brazo_libre()
        if not self.con_pid:
            raise ValueError("La placa no tiene el PID externo: hace falta el ADS1115 y el firmware 0.3 (vuelve a subirlo)")
        return brazo

    def _emitir_pid(self) -> dict:
        resumen = self.pid_resumen()
        self.difusor.emitir("pid_ajuste", **resumen)
        return resumen

    def pid_punto(self, articulacion: str, numero: int, grados: int) -> dict:
        """Guarda un punto de la calibración del sensor: el voltaje de ahora y el ángulo real que midió la persona."""
        brazo = self._brazo_pid()
        art = pid_externo.articulacion_con_sensor(articulacion)
        if numero not in (1, 2):
            raise ValueError("El punto es el 1 o el 2")
        if not 0 <= grados <= 180:
            raise ValueError("El ángulo debe estar entre 0 y 180°")
        mv = (brazo.sensores() or {}).get(art)
        if mv is None:
            raise ValueError(f"El sensor de {art} no dio lectura")
        puntos = self._puntos_pid.setdefault(art, {})
        puntos[numero] = (mv, int(grados))
        if len(puntos) == 2:
            cal = pid_externo.Calibracion(*puntos[1], *puntos[2])  # valida que estén separados
            self._avisar_pendiente(art, cal.mv_por_grado)
            brazo.comando(cal.orden(art))
            self.ajuste_pid.articulaciones[art].cal = cal
            pid_externo.guardar(self.ajuste_pid)
            del self._puntos_pid[art]
            self.correcciones.pop(art, None)
        return self._emitir_pid()

    def pid_corregir(self, articulacion: str, grados: float) -> dict:
        """Corrige la calibración con un ángulo medido con transportador en la pose de ahora (después del barrido)."""
        brazo = self._brazo_pid()
        art = pid_externo.articulacion_con_sensor(articulacion)
        aj = self.ajuste_pid.articulaciones[art]
        if aj.cal is None:
            raise ValueError(f"Primero calibra el sensor de {art} (Barrer)")
        if brazo.estado().moviendo:
            raise ValueError(f"{art} se está moviendo: espera a que se quede quieta y vuelve a medir")
        lecturas = [v for v in ((brazo.sensores() or {}).get(art) for _ in range(5)) if v is not None]
        if not lecturas:
            raise ValueError(f"El sensor de {art} no dio lectura")
        mv = sum(lecturas) / len(lecturas)
        antes = aj.cal.grados(mv)
        if abs(float(grados) - antes) > pid_externo.DIFERENCIA_CAL_MAX:
            raise ValueError(f"Eso corre la calibración {float(grados) - antes:+.0f}°, demasiado para el error de un servo "
                             "(3 a 4°). ¿Mediste en la escala de los diales (BASE 90 al frente, BRAZO 90 vertical, "
                             "ANTEBRAZO 175 horizontal)? Si estás seguro, calibra a mano con Punto 1 y Punto 2.")
        cal = aj.cal.corregida(mv, float(grados))
        brazo.comando(cal.orden(art))
        aj.cal = cal
        pid_externo.guardar(self.ajuste_pid)
        self.correcciones[art] = {"grados": float(grados), "antes": round(antes, 1),
                                  "diferencia": round(float(grados) - antes, 1)}
        return self._emitir_pid()

    def pid_borrar_puntos(self, articulacion: str) -> dict:
        self._puntos_pid.pop(pid_externo.articulacion_con_sensor(articulacion), None)
        return self._emitir_pid()

    def pid_ganancias(self, articulacion: str, kp, ki, kd, tolerancia) -> dict:
        if self.ensayo_pid is not None or self.barrido_pid is not None:
            raise Ocupado("Espera a que termine el ensayo o el barrido para cambiar las ganancias")
        art = pid_externo.articulacion_con_sensor(articulacion)
        kp, ki, kd = pid_externo.validar_ganancias(kp, ki, kd, tolerancia)
        aj = self.ajuste_pid.articulaciones[art]
        aj.kp, aj.ki, aj.kd, aj.tolerancia = kp, ki, kd, float(tolerancia)
        pid_externo.guardar(self.ajuste_pid)
        if self.con_pid and self.estado_pid and self.estado_pid["encendido"].get(art):
            self._brazo_pid().comando(f"PID {art} {kp:g} {ki:g} {kd:g}")   # encendido: con las ganancias nuevas
        return self._emitir_pid()

    def pid_encender(self, articulacion: str, encender: bool) -> dict:
        brazo = self._brazo_pid()
        art = pid_externo.articulacion_con_sensor(articulacion)
        aj = self.ajuste_pid.articulaciones[art]
        if encender:
            if aj.cal is None:
                raise ValueError(f"Primero calibra el sensor de {art}")
            if self.estado and self.estado["detenido"]:
                raise ValueError("El brazo está detenido: pulsa Reactivar antes de encender el PID")
            self._revisar_calibracion(brazo, art)
            try:
                brazo.comando(f"PID {art} {aj.kp:g} {aj.ki:g} {aj.kd:g}")
            except ErrorComando as e:
                if e.codigo == "SENSOR":
                    raise ValueError(f"El sensor de {art} da una lectura imposible ({e.parametros[-1] if e.parametros else '?'} mV): "
                                     "revisa el cable o vuelve a calibrarlo") from None
                raise
        else:
            brazo.comando(f"PID {art} OFF")
        brazo.comando("PIDSTAT")
        return self._emitir_pid()

    def _revisar_calibracion(self, brazo, art: str) -> None:
        """Antes de encender el PID o de un ensayo: que la placa tenga la calibración y que, con la articulación quieta,
        el sensor marque cerca de donde está el servo. Si no, el PID empujaría el brazo hacia un ángulo equivocado."""
        aj = self.ajuste_pid.articulaciones[art]
        e = pid_externo.parsear_pidstat(brazo.comando("PIDSTAT"))
        if e.medido[art] is None:   # la placa perdió la calibración (un reinicio que no se vio)
            brazo.comando(aj.cal.orden(art))
            e = pid_externo.parsear_pidstat(brazo.comando("PIDSTAT"))
            if e.medido[art] is None:
                raise ValueError(f"El sensor de {art} no da lectura: revisa el cable y el ADS1115 (SENSORS en la Consola)")
        if e.encendido[art] or brazo.estado().moviendo:
            return
        dif = e.medido[art] - e.referencia[art]
        if abs(dif) > pid_externo.DIFERENCIA_CAL_MAX:
            raise ValueError(f"La calibración de {art} no cuadra: el sensor marca {e.medido[art]:.0f}° y el servo está en "
                             f"{e.referencia[art]:.0f}° ({dif:+.0f}°). ¿Cambiaron los cables o el firmware? Vuelve a Barrer.")

    def _avisar_pendiente(self, art: str, mv_por_grado: float, r2: float | None = None) -> None:
        esperada = pid_externo.PENDIENTE_ESPERADA[art]
        if mv_por_grado * esperada < 0:
            texto = (f"La recta de {art} sube al revés de lo medido el 9 dic ({mv_por_grado:+.1f} mV/°, se esperaban "
                     f"{esperada:+.1f}): ¿están cruzados los cables del ADS1115 (brazo en A1, antebrazo en A2)?")
        elif not 0.6 <= mv_por_grado / esperada <= 1.6:
            texto = (f"La recta de {art} da {mv_por_grado:+.1f} mV/° y el 9 dic se midieron {esperada:+.1f}: revisa el "
                     "cable del sensor y vuelve a Barrer antes de usar el PID.")
        elif r2 is not None and r2 < 0.98:
            texto = f"La recta de {art} sale torcida (R² {r2:.3f}): el sensor tiene ruido o el servo se trabó. Vuelve a Barrer."
        else:
            return
        self.difusor.emitir("aviso", texto=texto)

    def pid_ensayo(self, articulacion: str, desde: int, hasta: int) -> dict:
        with self._candado_tareas:
            return self._pid_ensayo(articulacion, desde, hasta)

    def _pid_ensayo(self, articulacion: str, desde: int, hasta: int) -> dict:
        """El mismo escalón sin y con PID externo, en un hilo. Las muestras llegan como eventos 'pid_muestra'."""
        brazo = self._brazo_pid()
        art = pid_externo.articulacion_con_sensor(articulacion)
        aj = self.ajuste_pid.articulaciones[art]
        if aj.cal is None:
            raise ValueError(f"Primero calibra el sensor de {art}")
        if self.estado and self.estado["detenido"]:
            raise ValueError("El brazo está detenido: pulsa Reactivar antes del ensayo")
        desde, hasta = int(desde), int(hasta)
        lim = self.config.articulaciones[art]
        for g in (desde, hasta):
            if not lim.min <= g <= lim.max:
                raise ValueError(f"{art} va de {lim.min} a {lim.max}°")
        if abs(hasta - desde) < 5:
            raise ValueError("El escalón tiene que ser de 5° o más")
        if art in ("BRAZO", "ANTEBRAZO") and self.estado:
            pos = dict(self.estado["posiciones"])
            for g in (desde, hasta):
                pos[art] = g
                if not self.config.codo.permite(pos["BRAZO"], pos["ANTEBRAZO"]):
                    raise ValueError(f"Con {art} en {g}° el codo choca (ANTEBRAZO + BRAZO entre "
                                     f"{self.config.codo.min} y {self.config.codo.max})")
        self._revisar_calibracion(brazo, art)
        aj = dataclasses.replace(aj)   # las ganancias de este ensayo, aunque después se cambien
        self.ensayo_pid = {"articulacion": art, "desde": desde, "hasta": hasta, "modo": None, "cancelando": False,
                           "kp": aj.kp, "ki": aj.ki, "kd": aj.kd, "tolerancia": aj.tolerancia}
        threading.Thread(target=self._correr_ensayo, args=(brazo, art, desde, hasta, aj), daemon=True,
                         name="ensayo_pid").start()
        return self._emitir_pid()

    def _correr_ensayo(self, brazo, art: str, desde: int, hasta: int, aj) -> None:
        ensayo = self.ensayo_pid

        def al_muestrear(modo, m):
            if ensayo["modo"] != modo:
                ensayo["modo"] = modo
                self._emitir_pid()
            self.difusor.emitir("pid_muestra", modo=modo, t=m.t, ref=m.ref, med=m.med, orden=m.orden)

        resultado, error, carpeta = None, None, None
        self._local.silencio = True   # cientos de PIDSTAT: no llenar la consola
        try:
            resultado = pid_externo.ensayo(brazo, art, desde, hasta, aj, al_muestrear=al_muestrear,
                                           debe_parar=lambda: ensayo["cancelando"])
            carpeta = self._guardar_ensayo(art, desde, hasta, aj, resultado)
        except pid_externo.Cancelado:
            error = "Ensayo cancelado"
        except Exception as e:
            error = str(e)
        finally:
            self._local.silencio = False
        self.ensayo_pid = None
        try:
            self._repartir_eventos(brazo)
            if brazo is self.brazo:
                brazo.watchdog(WATCHDOG_WEB_MS)
        except ErrorRobot:
            pass
        self.difusor.emitir("pid_fin", error=error, articulacion=art, desde=desde, hasta=hasta,
                            ganancias={"kp": aj.kp, "ki": aj.ki, "kd": aj.kd, "tolerancia": aj.tolerancia},
                            metricas={m: d["metricas"] for m, d in resultado.items()} if resultado else None,
                            csv=pid_externo.csv_ensayo(art, resultado, aj) if resultado else None,
                            archivo=carpeta, simulado=isinstance(brazo.conexion, ConexionSimulada))
        self._emitir_pid()

    def pid_barrido(self, articulacion: str, desde: int | None = None, hasta: int | None = None, paso: int = 10) -> dict:
        with self._candado_tareas:
            return self._pid_barrido(articulacion, desde, hasta, paso)

    def _pid_barrido(self, articulacion: str, desde: int | None = None, hasta: int | None = None,
                     paso: int = 10) -> dict:
        """Calibración automática del sensor: recorre la articulación de a pasos, mide el voltaje en cada ángulo y
        ajusta una recta. Corre en un hilo; cada punto llega con el evento 'pid_ajuste'. Sin 'desde'/'hasta', todo lo
        que permiten los límites (y el codo, con la otra articulación donde está)."""
        brazo = self._brazo_pid()
        art = pid_externo.articulacion_con_sensor(articulacion)
        if self.estado and self.estado["detenido"]:
            raise ValueError("El brazo está detenido: pulsa Reactivar antes del barrido")
        lim = self.config.articulaciones[art]
        bajo, alto = lim.min, lim.max
        if art in ("BRAZO", "ANTEBRAZO"):
            pos = (self.estado or {}).get("posiciones") or brazo.estado().posiciones
            otra = pos["ANTEBRAZO" if art == "BRAZO" else "BRAZO"]
            a, b = self.config.codo.rango_de(art, otra)
            bajo, alto = max(bajo, math.ceil(a)), min(alto, math.floor(b))
            if alto - bajo < 10:
                raise ValueError(f"Con la otra articulación en {otra}° el codo deja a {art} solo de {bajo} a {alto}°: "
                                 "llévala cerca de HOME y vuelve a Barrer")
        desde = bajo if desde is None else int(desde)
        hasta = alto if hasta is None else int(hasta)
        for g in (desde, hasta):
            if not bajo <= g <= alto:
                raise ValueError(f"Ahora {art} puede ir de {bajo} a {alto}° (límites y codo)")
        angulos = pid_externo.angulos_barrido(desde, hasta, paso)
        self.barrido_pid = {"articulacion": art, "desde": desde, "hasta": hasta, "paso": int(paso),
                            "total": len(angulos), "puntos": [], "cancelando": False}
        threading.Thread(target=self._correr_barrido, args=(brazo, art, angulos), daemon=True,
                         name="barrido_pid").start()
        return self._emitir_pid()

    def pid_cancelar(self) -> dict:
        """Corta el barrido o el ensayo en curso al terminar el paso que está haciendo (sin soltar los servos)."""
        for tarea in (self.barrido_pid, self.ensayo_pid):
            if tarea is not None:
                tarea["cancelando"] = True
        return self.pid_resumen()

    def _correr_barrido(self, brazo, art: str, angulos: list[int]) -> None:
        barrido = self.barrido_pid
        inicio = ((self.estado or {}).get("posiciones") or {}).get(art)

        def al_medir(punto):
            barrido["puntos"].append(punto)
            self._emitir_pid()

        error, recta, cal, archivo = None, None, None, None
        simulado = isinstance(brazo.conexion, ConexionSimulada)
        self._local.silencio = True   # muchos STATUS y SENSORS: no llenar la consola
        try:
            pid_externo.barrido(brazo, art, angulos, al_medir=al_medir, debe_parar=lambda: barrido["cancelando"])
            validos = [(p["grados"], p["mv"]) for p in barrido["puntos"] if p["mv"] is not None]
            recta = pid_externo.recta_barrido(validos)
            cal = pid_externo.calibracion_de_recta(recta, angulos[0], angulos[-1])
            self._avisar_pendiente(art, recta["mv_por_grado"], recta["r2"])
            self.correcciones.pop(art, None)   # el barrido nuevo pisa la corrección anterior
            brazo.comando(cal.orden(art))
            self.ajuste_pid.articulaciones[art].cal = cal
            pid_externo.guardar(self.ajuste_pid)
            self._puntos_pid.pop(art, None)
        except pid_externo.Cancelado:
            error = "Barrido cancelado"
        except Exception as e:
            error = str(e)
        finally:
            self._local.silencio = False
        try:
            if barrido["puntos"]:
                archivo = self._guardar_barrido(art, barrido["puntos"], recta, cal, simulado)
            if inicio is not None and not barrido["cancelando"] and not brazo.estado().detenido:
                brazo.comando(f"MOVE {art} {int(inicio)}")   # vuelve a donde estaba
        except Exception:
            pass
        self.ultimo_barrido = {"articulacion": art, "puntos": barrido["puntos"], "recta": recta,
                               "cal": cal.lista() if cal else None, "error": error, "archivo": archivo,
                               "simulado": simulado}
        self.barrido_pid = None
        try:
            self._repartir_eventos(brazo)
            if brazo is self.brazo:
                brazo.watchdog(WATCHDOG_WEB_MS)
        except ErrorRobot:
            pass
        self.difusor.emitir("pid_barrido_fin", **self.ultimo_barrido)
        self._emitir_pid()

    def _guardar_barrido(self, art, puntos, recta, cal, simulado) -> str:
        """reportes/pid/<fecha>_barrido_<ART>[_simulador].csv y .json."""
        carpeta = banco.reporte.CARPETA_REPORTES / "pid"
        carpeta.mkdir(parents=True, exist_ok=True)
        nombre = time.strftime("%Y-%m-%d_%H-%M-%S") + f"_barrido_{art}" + ("_simulador" if simulado else "")
        (carpeta / f"{nombre}.csv").write_text(pid_externo.csv_barrido(art, puntos, recta), encoding="utf-8")
        (carpeta / f"{nombre}.json").write_text(json.dumps({
            "articulacion": art, "simulado": simulado, "puntos": puntos, "recta": recta,
            "calibracion": cal.lista() if cal else None,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return f"reportes/pid/{nombre}.csv"

    def _guardar_ensayo(self, art, desde, hasta, aj, resultado) -> str:
        """reportes/pid/<fecha>_<ART>.csv y .json (con el simulador también, marcados)."""
        carpeta = banco.reporte.CARPETA_REPORTES / "pid"
        carpeta.mkdir(parents=True, exist_ok=True)
        simulado = isinstance(self.brazo.conexion, ConexionSimulada) if self.brazo else False
        nombre = time.strftime("%Y-%m-%d_%H-%M-%S") + f"_{art}" + ("_simulador" if simulado else "")
        (carpeta / f"{nombre}.csv").write_text(pid_externo.csv_ensayo(art, resultado, aj), encoding="utf-8")
        (carpeta / f"{nombre}.json").write_text(json.dumps({
            "articulacion": art, "desde": desde, "hasta": hasta, "simulado": simulado,
            "ganancias": {"kp": aj.kp, "ki": aj.ki, "kd": aj.kd}, "tolerancia": aj.tolerancia,
            "calibracion": aj.cal.lista() if aj.cal else None,
            "metricas": {m: d["metricas"] for m, d in resultado.items()},
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return f"reportes/pid/{nombre}.csv"

    # ------------------------------------------------------------ pruebas
    def lista_pruebas(self) -> list[dict]:
        return [
            {"id": p.id, "nombre": p.nombre, "descripcion": p.descripcion, "requiere_operador": p.requiere_operador}
            for p in banco.PRUEBAS
        ]

    def ejecutar_pruebas(self, ids: list[str], automatico: bool, opciones: dict) -> dict:
        with self._candado_tareas:
            return self._ejecutar_pruebas(ids, automatico, opciones)

    def _ejecutar_pruebas(self, ids: list[str], automatico: bool, opciones: dict) -> dict:
        brazo = self._brazo_libre()
        desconocidas = [i for i in ids if i not in banco.POR_ID]
        if not ids or desconocidas:
            raise ValueError(f"Pruebas inválidas: {', '.join(desconocidas) or 'ninguna elegida'}")
        if brazo.estado().detenido:
            brazo.habilitar()
        pruebas = [banco.POR_ID[i] for i in ids]
        self._operador = OperadorWeb(self.difusor) if not automatico else None
        operador = self._operador or banco.OperadorAutomatico(lambda m: self.difusor.emitir("aviso", texto=m.strip()))
        self._sesion = banco.Sesion()
        self.corrida = {"ids": ids, "actual": None, "hechas": [], "automatico": automatico, "cancelando": False}
        ctx = banco.Contexto(brazo, self.config, operador, {k: v for k, v in opciones.items() if v is not None})
        threading.Thread(target=self._correr, args=(pruebas, ctx, automatico), daemon=True, name="pruebas").start()
        return self.corrida

    def _correr(self, pruebas, ctx, automatico: bool) -> None:
        sesion = self._sesion
        self.difusor.emitir("corrida", **self.corrida)

        def al_empezar(p):
            self.corrida["actual"] = p.id
            self.difusor.emitir("corrida", **self.corrida)

        def al_terminar(r):
            self.corrida["hechas"].append(_resultado_json(r))
            self.corrida["actual"] = None
            self.difusor.emitir("corrida", **self.corrida)

        resultados = []
        try:
            resultados = banco.ejecutar(pruebas, ctx, al_empezar, al_terminar, debe_parar=lambda: self.corrida["cancelando"])
        except Exception as e:  # nunca dejar la página esperando
            self.difusor.emitir("aviso", texto=f"La corrida se interrumpió: {e}")
        brazo = ctx.brazo
        carpeta = None
        if resultados:
            carpeta = sesion.guardar(resultados, {
                "conexion": brazo.conexion.descripcion,
                "firmware": f"{brazo.info['firmware']} v{brazo.info['version']}" if brazo.info else "?",
                "configuracion": str(self.config.ruta),
                "modo": "automático" if automatico else "con operador",
            })
        else:
            sesion.descartar()  # no se llegó a probar nada: no hay reporte que guardar
        self._sesion = None
        self._operador = None
        self.corrida = None
        try:
            if brazo is self.brazo:
                brazo.watchdog(WATCHDOG_WEB_MS)
        except ErrorRobot:
            pass
        self.difusor.emitir("fin_corrida", reporte=carpeta.name if carpeta else None, resultados=[_resultado_json(r) for r in resultados])

    def cancelar_pruebas(self) -> None:
        if self.corrida is None:
            return
        self.corrida["cancelando"] = True
        if self._operador:
            self._operador.cancelado.set()
        self.difusor.emitir("corrida", **self.corrida)

    def responder(self, valor) -> None:
        operador = self._operador
        if operador is None or operador.pregunta_actual is None:
            raise ValueError("No hay ninguna pregunta pendiente")
        if operador.pregunta_actual["tipo"] == "numero":
            try:
                valor = float(str(valor).replace(",", "."))
            except ValueError:
                raise ValueError("Escribe un número, por ejemplo 2.5") from None
            if valor < 0:
                raise ValueError("El desvío no puede ser negativo")
        operador.responder(valor)

    # ------------------------------------------------------------ reportes
    def reportes(self) -> list[dict]:
        salida = []
        if banco.reporte.CARPETA_REPORTES.exists():
            for carpeta in sorted(banco.reporte.CARPETA_REPORTES.iterdir(), reverse=True):
                archivo = carpeta / "resultados.json"
                if archivo.is_file():
                    try:
                        datos = json.loads(archivo.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        continue
                    salida.append({"nombre": carpeta.name, "fecha": datos.get("fecha"), "aprobado": datos.get("aprobado"),
                                   "resumen": datos.get("resumen"), "conexion": datos.get("conexion")})
        return salida

    def reporte(self, nombre: str) -> dict:
        carpeta = _carpeta_reporte(nombre)
        return json.loads((carpeta / "resultados.json").read_text(encoding="utf-8"))


def _carpeta_reporte(nombre: str) -> Path:
    base = banco.reporte.CARPETA_REPORTES.resolve()
    carpeta = (base / nombre).resolve()
    if carpeta.parent != base or not (carpeta / "resultados.json").is_file():
        raise FileNotFoundError(nombre)
    return carpeta


def _punto_json(p: cinematica.Punto) -> dict:
    return {"x": round(p.x, 1), "y": round(p.y, 1), "z": round(p.z, 1)}


def _solucion_json(s: cinematica.Solucion) -> dict:
    return {"pose": s.pose, "pedido": _punto_json(s.pedido), "alcanzado": _punto_json(s.alcanzado),
            "error_mm": round(s.error_mm, 2)}


def _resultado_json(r: banco.Resultado) -> dict:
    return {"id": r.id, "nombre": r.nombre, "veredicto": r.veredicto.value, "duracion_s": r.duracion_s,
            "detalle": r.detalle, "mediciones": r.mediciones, "confirmado": r.confirmado}


__all__ = ["Ocupado", "Servicio", "ErrorConfig"]

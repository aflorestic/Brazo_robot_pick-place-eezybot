"""Driver de alto nivel del EEZYbotARM.

Ejemplo:
    from eezybot import Brazo, ConexionSimulada
    with Brazo(ConexionSimulada()) as brazo:
        brazo.mover("BASE", 120)
        brazo.gripper(abrir=True)
        print(brazo.estado())
"""
from __future__ import annotations

from typing import Callable

from .config import Config
from .conexion import Conexion
from .protocolo import (
    ARTICULACIONES,
    ErrorComando,
    ErrorRobot,
    Estado,
    SinRespuesta,
    es_espontanea,
    es_ready,
    normalizar_articulacion,
    parsear_codo,
    parsear_estado,
    parsear_info,
    parsear_limites,
    parsear_sensores,
)

Registro = Callable[[float, str, str], None]  # (tiempo_s, ">" o "<", línea)

ESPERA_READY_S = 3.0      # un Uno/Nano tarda ~1.5 s en reiniciar al abrir el puerto
TIMEOUT_COMANDO_S = 1.0
INTERVALO_SONDEO_S = 0.05
INTENTOS_PING = 3


class Brazo:
    def __init__(self, conexion: Conexion, config: Config | None = None, registro: Registro | None = None):
        self.conexion = conexion
        self.config = config
        self.reloj = conexion.reloj
        self.registro = registro
        self.info: dict[str, str] | None = None
        self.eventos: list[tuple[float, str]] = []
        self.sin_codo = False  # el Arduino tiene un firmware anterior al 0.2, que no conoce LIMITS CODO
        self.reinicios = 0  # veces que el Arduino se reinició durante la sesión

    # ------------------------------------------------------------ conexión
    def conectar(self, espera_ready: float = ESPERA_READY_S) -> dict[str, str]:
        self.conexion.abrir()
        self._esperar_ready(espera_ready)
        # Si la placa no se reinicia al abrir el puerto, no llega READY:
        # PING confirma igual que el firmware está vivo. Algunas placas tardan más
        # en arrancar, así que se reintenta; al final se fuerza un reinicio por DTR.
        self._ping_con_reintentos(espera_ready)
        self.info = parsear_info(self.comando("INFO"))
        self.reinicios = 0
        if self.config is not None:
            self.aplicar_config()
        return self.info

    def _esperar_ready(self, segundos: float) -> bool:
        limite = self.reloj.ahora() + segundos
        while (resto := limite - self.reloj.ahora()) > 0:
            linea = self.conexion.leer_linea(resto)
            if linea is None:
                return False
            self._registrar("<", linea)
            if es_ready(linea):
                return True
        return False

    def _ping_con_reintentos(self, espera_ready: float) -> None:
        for _ in range(INTENTOS_PING):
            try:
                self.ping()
                return
            except SinRespuesta:
                pass
        if self.conexion.reiniciar_placa():
            self._registrar("-", "sin respuesta: reiniciando la placa por DTR")
            self._esperar_ready(espera_ready)
            try:
                self.ping()
                return
            except SinRespuesta:
                pass
        detalle = self.conexion.diagnostico()
        raise SinRespuesta("El robot no respondió a 'PING'" + (f". {detalle}" if detalle else ""))

    def aplicar_config(self) -> None:
        """Envía límites, home y velocidad de calibracion.json al firmware."""
        if self.config is None:
            raise RuntimeError("Este brazo no tiene configuración")
        for nombre, lim in self.config.articulaciones.items():
            self.comando(f"LIMITS {nombre} {lim.min} {lim.max} {lim.home}")
        try:
            self.comando(f"LIMITS CODO {self.config.codo.min} {self.config.codo.max}")
            self.sin_codo = False
        except ErrorComando as e:
            if e.codigo == "RANGO":  # firmware 0.3 o anterior: su codo era la resta y no acepta más de 180
                raise ErrorRobot("La placa tiene un firmware anterior al 0.4, con el límite del codo viejo (la resta "
                                 "ANTEBRAZO - BRAZO), que ya no protege a este robot. Vuelve a subir eezybot_fw.") from e
            if e.codigo != "ART":
                raise
            self.sin_codo = True
        self.comando(f"SPEED {self.config.velocidad_grados_s}")

    def cerrar(self) -> None:
        self.conexion.cerrar()

    def __enter__(self) -> "Brazo":
        self.conectar()
        return self

    def __exit__(self, *exc) -> None:
        self.cerrar()

    # ------------------------------------------------------------ protocolo
    def comando(self, linea: str, timeout: float = TIMEOUT_COMANDO_S) -> str:
        """Envía una línea y devuelve la respuesta. Lanza ErrorComando si es ERR."""
        # Lo que llegó sin que se pidiera (un aviso, la respuesta tardía de una orden que ya
        # se dio por perdida, la basura de un reinicio) no es la respuesta de esta orden: si
        # quedara en la entrada, todas las respuestas siguientes llegarían corridas un lugar.
        while (vieja := self.conexion.leer_linea(0)) is not None:
            self._registrar("<", vieja)
            if es_espontanea(vieja):
                self._evento(vieja)
        self._registrar(">", linea)
        self.conexion.escribir_linea(linea)
        limite = self.reloj.ahora() + timeout
        while True:
            resto = limite - self.reloj.ahora()
            respuesta = self.conexion.leer_linea(resto) if resto > 0 else None
            if respuesta is None:
                raise SinRespuesta(f"El robot no respondió a {linea!r} en {timeout:g} s")
            self._registrar("<", respuesta)
            if not respuesta:
                continue
            if es_espontanea(respuesta):
                self._evento(respuesta)
                continue
            if respuesta.startswith("ERR"):
                raise ErrorComando(respuesta)
            return respuesta

    def escuchar(self, segundos: float) -> list[str]:
        """Lee durante un tiempo los mensajes espontáneos (READY, EVT)."""
        recibidos = []
        limite = self.reloj.ahora() + segundos
        while (resto := limite - self.reloj.ahora()) > 0:
            linea = self.conexion.leer_linea(resto)
            if linea is None:
                break
            self._registrar("<", linea)
            if es_espontanea(linea):
                self._evento(linea)
            recibidos.append(linea)
        return recibidos

    def _evento(self, linea: str) -> None:
        self.eventos.append((self.reloj.ahora(), linea))
        if es_ready(linea):
            self.reinicios += 1

    def _registrar(self, direccion: str, linea: str) -> None:
        if self.registro is not None:
            self.registro(self.reloj.ahora(), direccion, linea)

    # ------------------------------------------------------------ consultas
    def ping(self) -> float:
        """Devuelve la latencia en segundos."""
        t0 = self.reloj.ahora()
        respuesta = self.comando("PING")
        if respuesta != "PONG":
            raise ErrorComando(f"ERR RESPUESTA {respuesta}")
        return self.reloj.ahora() - t0

    def estado(self) -> Estado:
        return parsear_estado(self.comando("STATUS"))

    def limites(self, articulacion: str) -> tuple[int, int, int]:
        return parsear_limites(self.comando(f"LIMITS {normalizar_articulacion(articulacion)}"))

    def codo(self) -> tuple[int, int]:
        return parsear_codo(self.comando("LIMITS CODO"))

    def sensores(self) -> dict[str, int | None] | None:
        """Voltaje de los potenciómetros de BASE, BRAZO y ANTEBRAZO en mV (ADS1115).

        None si la placa no tiene el ADS1115 (no activado en el firmware, o no responde). Mide aunque los servos
        estén sueltos tras STOP, así que sirve para mover el brazo a mano y ver las lecturas.
        """
        try:
            return parsear_sensores(self.comando("SENSORS"))
        except ErrorComando as e:
            if e.codigo == "NOSENSOR":
                return None
            if e.codigo == "CMD":
                raise ErrorRobot("El firmware de la placa no sabe leer sensores (es anterior al 9 dic 2026). "
                                 "Sube otra vez firmware/eezybot_fw") from None
            raise

    # ------------------------------------------------------------ movimiento
    def mover(self, articulacion: str, grados: int, ms: int | None = None, esperar: bool = True) -> Estado | None:
        art = normalizar_articulacion(articulacion)
        self.comando(_con_ms(f"MOVE {art} {int(grados)}", ms))
        return self.esperar_quieto() if esperar else None

    def mover_varias(self, pose: dict[str, int], ms: int | None = None, esperar: bool = True) -> Estado | None:
        """Mueve varias articulaciones a la vez; las que no se nombran se quedan donde están."""
        destino = {normalizar_articulacion(a): int(g) for a, g in pose.items()}
        actual = self.estado().posiciones
        grados = " ".join(str(destino.get(a, actual[a])) for a in ARTICULACIONES)
        self.comando(_con_ms(f"MOVEALL {grados}", ms))
        return self.esperar_quieto() if esperar else None

    def seguir(self, pose: dict[str, int]) -> None:
        """Movimiento fluido: el firmware persigue la pose con aceleración limitada.

        Se puede llamar muchas veces por segundo (por ejemplo, mientras se arrastra
        un control) y el brazo no frena entre una orden y otra.
        """
        destino = {normalizar_articulacion(a): int(g) for a, g in pose.items()}
        faltan = [a for a in ARTICULACIONES if a not in destino]
        if faltan:
            actual = self.estado().posiciones
            destino.update({a: actual[a] for a in faltan})
        self.comando("TRACK " + " ".join(str(destino[a]) for a in ARTICULACIONES))

    def aceleracion(self, grados_s2: int) -> None:
        self.comando(f"ACCEL {int(grados_s2)}")

    def gripper(self, abrir: bool, ms: int | None = None, esperar: bool = True) -> Estado | None:
        self.comando(_con_ms(f"GRIP {'OPEN' if abrir else 'CLOSE'}", ms))
        return self.esperar_quieto() if esperar else None

    def home(self, ms: int | None = None, esperar: bool = True) -> Estado | None:
        self.comando(_con_ms("HOME", ms))
        return self.esperar_quieto() if esperar else None

    def velocidad(self, grados_s: int) -> None:
        self.comando(f"SPEED {int(grados_s)}")

    def watchdog(self, ms: int) -> None:
        """Si pasan ms sin comandos, el firmware suelta los servos. 0 lo apaga."""
        self.comando(f"WATCHDOG {int(ms)}")

    def parar(self) -> None:
        self.comando("STOP")

    def habilitar(self) -> None:
        self.comando("ENABLE")

    def esperar_quieto(self, timeout: float = 65.0) -> Estado:
        """Consulta STATUS hasta que terminen los movimientos (o se active STOP)."""
        limite = self.reloj.ahora() + timeout
        while True:
            estado = self.estado()
            if not estado.moviendo or estado.detenido:
                return estado
            if self.reloj.ahora() >= limite:
                raise SinRespuesta(f"El movimiento no terminó en {timeout:g} s")
            self.reloj.dormir(INTERVALO_SONDEO_S)


def _con_ms(linea: str, ms: int | None) -> str:
    return linea if ms is None else f"{linea} {int(ms)}"

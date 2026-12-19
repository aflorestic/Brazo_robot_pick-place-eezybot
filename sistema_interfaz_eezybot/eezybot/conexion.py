"""Formas de hablar con el firmware: puerto serie real o simulador."""
from __future__ import annotations

from abc import ABC, abstractmethod

from .reloj import Reloj

BAUDIOS = 115200

# Nombres típicos de puertos de Arduino (Mac, Linux, clones con CH340).
_PATRONES_ARDUINO = ("usbmodem", "usbserial", "wchusbserial", "ttyACM", "ttyUSB")


class Conexion(ABC):
    reloj: Reloj

    @abstractmethod
    def abrir(self) -> None: ...

    @abstractmethod
    def cerrar(self) -> None: ...

    @abstractmethod
    def escribir_linea(self, linea: str) -> None: ...

    @abstractmethod
    def leer_linea(self, timeout: float) -> str | None:
        """Devuelve una línea sin el salto final, o None si pasa el timeout."""

    def descartar_entrada(self) -> None:
        """Borra lo que haya llegado y nadie leyó."""

    def reiniciar_placa(self) -> bool:
        """Reinicia el Arduino si la conexión lo permite. Devuelve True si lo hizo."""
        return False

    def diagnostico(self) -> str:
        """Texto para el usuario cuando el firmware no contesta."""
        return ""

    @property
    def descripcion(self) -> str:
        return self.__class__.__name__


class ConexionSerie(Conexion):
    """Puerto USB real hacia el Arduino."""

    def __init__(self, puerto: str, baudios: int = BAUDIOS):
        self.puerto = puerto
        self.baudios = baudios
        self.reloj = Reloj()
        self._serie = None
        self._buffer = bytearray()
        self._bytes_recibidos = 0
        self._muestra = bytearray()  # primeros bytes que llegaron, para el diagnóstico

    @property
    def descripcion(self) -> str:
        return f"puerto {self.puerto}"

    def abrir(self) -> None:
        import serial  # pyserial

        self._serie = serial.Serial(self.puerto, self.baudios, timeout=0.05)
        self._serie.dtr = True  # explícito: igual que el Monitor Serie del Arduino IDE
        self._buffer.clear()
        self._bytes_recibidos = 0
        self._muestra.clear()

    def cerrar(self) -> None:
        if self._serie is not None:
            self._serie.close()
            self._serie = None

    def escribir_linea(self, linea: str) -> None:
        self._requiere_abierto().write((linea + "\n").encode("ascii"))

    def leer_linea(self, timeout: float) -> str | None:
        serie = self._requiere_abierto()
        limite = self.reloj.ahora() + timeout
        while True:
            fin = self._buffer.find(b"\n")
            if fin >= 0:
                crudo = bytes(self._buffer[:fin])
                del self._buffer[: fin + 1]
                return crudo.decode("ascii", errors="replace").strip("\r")
            if self.reloj.ahora() >= limite and not serie.in_waiting:   # con timeout 0 igual recoge lo que ya llegó
                return None
            datos = serie.read(serie.in_waiting or 1)
            if datos:
                self._buffer.extend(datos)
                self._bytes_recibidos += len(datos)
                if len(self._muestra) < 80:
                    self._muestra.extend(datos[: 80 - len(self._muestra)])

    def descartar_entrada(self) -> None:
        serie = self._requiere_abierto()
        serie.reset_input_buffer()
        self._buffer.clear()

    def reiniciar_placa(self) -> bool:
        """Pulso en DTR: reinicia un Uno o un Nano igual que el botón de reset."""
        serie = self._requiere_abierto()
        serie.dtr = False
        self.reloj.dormir(0.1)
        serie.reset_input_buffer()
        self._buffer.clear()
        serie.dtr = True
        return True

    def diagnostico(self) -> str:
        if self._bytes_recibidos == 0:
            return (
                f"No llegó ni un byte desde {self.puerto}. Posibles causas: la placa no tiene cargado "
                "eezybot_fw.ino, se reinicia sin parar (servos alimentados desde el Arduino) "
                "o el Monitor Serie de otro programa sigue abierto."
            )
        return (
            f"Llegaron {self._bytes_recibidos} bytes pero no son respuestas del firmware: "
            f"{bytes(self._muestra)!r}. Suele ser otro programa cargado en la placa "
            f"o una velocidad distinta de {self.baudios} baudios."
        )

    def _requiere_abierto(self):
        if self._serie is None:
            raise RuntimeError("La conexión no está abierta")
        return self._serie


def listar_puertos() -> list[tuple[str, str]]:
    """[(dispositivo, descripción)] de todos los puertos serie."""
    from serial.tools import list_ports

    return [(p.device, p.description or "") for p in list_ports.comports()]


# Fabricantes de chips USB-serie que usan las placas Arduino y sus clones.
# En Windows los puertos se llaman COM3, COM5…, así que el nombre no sirve: se reconoce por el VID.
_VID_ARDUINO = {
    0x2341, 0x2A03,  # Arduino (originales)
    0x1A86,          # WCH CH340/CH341 (clones de Uno y Nano)
    0x10C4,          # Silicon Labs CP210x
    0x0403,          # FTDI (Nano antiguos)
}
_PALABRAS_ARDUINO = ("arduino", "ch340", "ch341", "cp210", "usb-serial", "usb serial")


def detectar_arduino() -> str | None:
    """Devuelve el puerto si hay exactamente un candidato a Arduino (Mac, Linux o Windows)."""
    from serial.tools import list_ports

    candidatos = []
    for p in list_ports.comports():
        desc = (p.description or "").lower()
        if (p.vid in _VID_ARDUINO or any(pat in p.device for pat in _PATRONES_ARDUINO)
                or any(palabra in desc for palabra in _PALABRAS_ARDUINO)):
            candidatos.append(p.device)
    # En Mac cada placa aparece como /dev/cu.* y /dev/tty.*: preferimos cu.
    cu = [c for c in candidatos if "/dev/tty." not in c]
    candidatos = cu or candidatos
    return candidatos[0] if len(candidatos) == 1 else None

"""Formato de los mensajes entre la PC y el firmware del Arduino.

Cada orden es una línea de texto y el firmware contesta con una línea.
Las líneas que empiezan con READY o EVT llegan sin que se pidan.
"""
from __future__ import annotations

from dataclasses import dataclass

ARTICULACIONES = ("BASE", "BRAZO", "ANTEBRAZO", "GRIPPER")
SENSORES = ("BASE", "BRAZO", "ANTEBRAZO")  # las que tienen potenciómetro leído por el ADS1115 (SENSORS)


class ErrorRobot(Exception):
    """Error general de comunicación con el robot."""


class SinRespuesta(ErrorRobot):
    """El firmware no contestó a tiempo."""


class ErrorComando(ErrorRobot):
    """El firmware contestó ERR (comando rechazado)."""

    def __init__(self, linea: str):
        partes = linea.split()
        self.linea = linea
        self.codigo = partes[1] if len(partes) > 1 else "DESCONOCIDO"
        self.parametros = partes[2:]
        super().__init__(f"El robot rechazó el comando: {linea}")


@dataclass(frozen=True)
class Estado:
    posiciones: dict[str, int]
    moviendo: bool
    detenido: bool

    def lista(self) -> list[int]:
        return [self.posiciones[a] for a in ARTICULACIONES]


def normalizar_articulacion(nombre: str) -> str:
    n = nombre.strip().upper()
    if n not in ARTICULACIONES:
        raise ValueError(f"Articulación desconocida: {nombre!r}. Usa una de {', '.join(ARTICULACIONES)}")
    return n


def parsear_estado(linea: str) -> Estado:
    """'POS 90 90 150 0 MOV 0 STOP 0' -> Estado."""
    p = linea.split()
    if len(p) != 9 or p[0] != "POS" or p[5] != "MOV" or p[7] != "STOP":
        raise ErrorRobot(f"Respuesta de STATUS inválida: {linea!r}")
    pos = {a: int(v) for a, v in zip(ARTICULACIONES, p[1:5])}
    return Estado(pos, p[6] == "1", p[8] == "1")


def parsear_limites(linea: str) -> tuple[int, int, int]:
    """'LIM BASE 0 180 90' -> (min, max, home)."""
    p = linea.split()
    if len(p) != 5 or p[0] != "LIM":
        raise ErrorRobot(f"Respuesta de LIMITS inválida: {linea!r}")
    return int(p[2]), int(p[3]), int(p[4])


def parsear_codo(linea: str) -> tuple[int, int]:
    """'LIM CODO 210 327' -> (min, max) de ANTEBRAZO + BRAZO."""
    p = linea.split()
    if len(p) != 4 or p[:2] != ["LIM", "CODO"]:
        raise ErrorRobot(f"Respuesta de LIMITS CODO inválida: {linea!r}")
    return int(p[2]), int(p[3])


def parsear_sensores(linea: str) -> dict[str, int | None]:
    """'SENS 1027 1662 -1' -> {'BASE': 1027, 'BRAZO': 1662, 'ANTEBRAZO': None} en mV (None: esa lectura falló)."""
    p = linea.split()
    if len(p) != 1 + len(SENSORES) or p[0] != "SENS":
        raise ErrorRobot(f"Respuesta de SENSORS inválida: {linea!r}")
    try:
        valores = [int(v) for v in p[1:]]
    except ValueError:
        raise ErrorRobot(f"Respuesta de SENSORS inválida: {linea!r}") from None
    return {a: (v if v >= 0 else None) for a, v in zip(SENSORES, valores)}


def parsear_info(linea: str) -> dict[str, str]:
    """'OK EEZYBOT-FW 0.2 J=4' -> {'firmware': 'EEZYBOT-FW', 'version': '0.2', 'articulaciones': '4'}."""
    p = linea.split()
    if len(p) < 4 or p[0] != "OK" or not p[3].startswith("J="):
        raise ErrorRobot(f"Respuesta de INFO inválida: {linea!r}")
    return {"firmware": p[1], "version": p[2], "articulaciones": p[3][2:]}


def es_ready(linea: str) -> bool:
    """El saludo de la placa al arrancar. Puede venir con basura delante: el ESP8266 escribe al
    arrancar unos bytes a otra velocidad, y sin un salto de línea quedan pegados al READY."""
    return linea.startswith("READY") or "READY " in linea


def es_espontanea(linea: str) -> bool:
    return es_ready(linea) or linea.startswith("EVT")

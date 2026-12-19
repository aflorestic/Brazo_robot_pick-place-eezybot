"""Carga y valida config/calibracion.json."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .protocolo import ARTICULACIONES

RAIZ = Path(__file__).resolve().parent.parent
CONFIG_POR_DEFECTO = RAIZ / "config" / "calibracion.json"


@dataclass(frozen=True)
class Limites:
    min: int
    max: int
    home: int


@dataclass(frozen=True)
class Codo:
    """Rango permitido de ANTEBRAZO + BRAZO: fuera de él las piezas chocan entre sí o con la base.

    Es la SUMA porque en el robot real los dos servos del hombro giran en sentidos opuestos (9 dic 2026; ver
    sentido_brazo en cinematica.py): el ángulo real del codo es ANTEBRAZO + BRAZO - (antebrazo_horizontal + 180).
    Hasta el firmware 0.3 era la resta ANTEBRAZO - BRAZO.
    """
    min: int = 210
    max: int = 327

    @staticmethod
    def valor(brazo: float, antebrazo: float) -> float:
        return antebrazo + brazo

    def permite(self, brazo: float, antebrazo: float) -> bool:
        return self.min <= self.valor(brazo, antebrazo) <= self.max

    def rango_de(self, art: str, otra: float) -> tuple[float, float]:
        """Dónde puede ir `art` (BRAZO o ANTEBRAZO) con la otra articulación en `otra` grados."""
        return self.min - otra, self.max - otra


@dataclass
class Config:
    articulaciones: dict[str, Limites]
    codo: Codo = Codo()
    velocidad_grados_s: int = 60
    puerto: str | None = None
    secuencia_pick_place: list[dict] = field(default_factory=list)
    pruebas: dict = field(default_factory=dict)
    ruta: Path | None = None

    def prueba(self, clave: str, defecto):
        return self.pruebas.get(clave, defecto)


class ErrorConfig(ValueError):
    pass


def cargar(ruta: str | Path | None = None) -> Config:
    ruta = Path(ruta) if ruta else CONFIG_POR_DEFECTO
    return _desde_datos(_leer(ruta), ruta)


def guardar_articulaciones(ruta: str | Path, articulaciones: dict[str, dict]) -> None:
    """Reemplaza los límites en calibracion.json, conservando el resto del archivo.

    Valida todo antes de escribir: si algo no cuadra, el archivo queda como estaba.
    """
    ruta = Path(ruta)
    datos = _leer(ruta)
    datos["articulaciones"] = {a: dict(articulaciones[a]) for a in ARTICULACIONES}
    _desde_datos(datos, ruta)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporal.replace(ruta)


def _leer(ruta: Path) -> dict:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ErrorConfig(f"No existe el archivo de configuración: {ruta}") from None
    except json.JSONDecodeError as e:
        raise ErrorConfig(f"{ruta} no es JSON válido (línea {e.lineno}): {e.msg}") from None


def _desde_datos(datos: dict, ruta: Path) -> Config:
    arts = {}
    for nombre in ARTICULACIONES:
        a = datos.get("articulaciones", {}).get(nombre)
        if a is None:
            raise ErrorConfig(f"Falta la articulación {nombre} en {ruta}")
        lim = Limites(int(a["min"]), int(a["max"]), int(a["home"]))
        if not (0 <= lim.min < lim.max <= 180 and lim.min <= lim.home <= lim.max):
            raise ErrorConfig(f"{nombre}: se necesita 0 <= min < max <= 180 y home entre min y max ({lim})")
        arts[nombre] = lim

    c = datos.get("codo", {})
    codo = Codo(int(c.get("min", Codo.min)), int(c.get("max", Codo.max)))
    if not 0 <= codo.min < codo.max <= 360:
        raise ErrorConfig(f"codo: se necesita 0 <= min < max <= 360 ({codo}); es la suma ANTEBRAZO + BRAZO")
    if not codo.permite(arts["BRAZO"].home, arts["ANTEBRAZO"].home):
        raise ErrorConfig(f"El reposo no es posible: el home del ANTEBRAZO más el del BRAZO debe quedar entre {codo.min} y {codo.max}")

    velocidad = int(datos.get("velocidad_grados_s", 60))
    if not 1 <= velocidad <= 360:
        raise ErrorConfig("velocidad_grados_s debe estar entre 1 y 360")

    config = Config(
        articulaciones=arts,
        codo=codo,
        velocidad_grados_s=velocidad,
        puerto=datos.get("puerto"),
        secuencia_pick_place=list(datos.get("secuencia_pick_place", [])),
        pruebas=dict(datos.get("pruebas", {})),
        ruta=ruta,
    )
    _validar_secuencia(config)
    return config


def _validar_secuencia(config: Config) -> None:
    reposo = {a: lim.home for a, lim in config.articulaciones.items()}
    pose = dict(reposo)
    for n, paso in enumerate(config.secuencia_pick_place, 1):
        accion = paso.get("accion")
        if accion == "mover":
            for art, grados in paso.get("pose", {}).items():
                lim = config.articulaciones.get(art.upper())
                if lim is None:
                    raise ErrorConfig(f"Paso {n} de la secuencia: articulación desconocida {art!r}")
                if not lim.min <= int(grados) <= lim.max:
                    raise ErrorConfig(f"Paso {n} de la secuencia: {art}={grados} está fuera de {lim.min}..{lim.max}")
                pose[art.upper()] = int(grados)
            if not config.codo.permite(pose["BRAZO"], pose["ANTEBRAZO"]):
                raise ErrorConfig(f"Paso {n} de la secuencia: BRAZO={pose['BRAZO']} y ANTEBRAZO={pose['ANTEBRAZO']} chocan (ver codo)")
        elif accion == "gripper":
            if str(paso.get("valor", "")).upper() not in ("OPEN", "CLOSE"):
                raise ErrorConfig(f"Paso {n} de la secuencia: el gripper solo acepta OPEN o CLOSE")
        elif accion == "home":
            pose = dict(reposo)
        else:
            raise ErrorConfig(f"Paso {n} de la secuencia: acción desconocida {accion!r}")

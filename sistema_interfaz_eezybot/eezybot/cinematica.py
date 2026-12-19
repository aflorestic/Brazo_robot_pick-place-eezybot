"""Cinemática directa e inversa del EEZYbotARM MK1.

    directa: ángulos de los servos (grados, los mismos que usa el firmware) -> dónde queda la pinza
    inversa: un punto X, Y, Z -> los ángulos que llevan la pinza ahí, o FueraDeAlcance si no se puede

Coordenadas, en milímetros:
    origen  sobre la mesa, justo debajo del eje de giro de la base
    X       hacia el frente del robot (hacia donde mira con BASE 90)
    Y       hacia su izquierda
    Z       hacia arriba: es la altura sobre la mesa

El punto calculado es el punto de agarre: entre los dos dedos, a media altura, 10 mm antes de la punta.
Es el mismo punto del laboratorio de dinámica (tcp_dh en dinamica/modelo.py).

Por qué alcanzan dos ángulos para el plano del brazo: el EEZYbot tiene tres paralelogramos que mantienen la
pinza siempre horizontal. Entonces, visto de costado, la pinza queda al final de dos palos y un tramo fijo:
    - el brazo (pieza 004), del hombro al codo, inclinado alfa sobre la mesa; lo mueve el servo BRAZO;
    - el antebrazo (pieza 005), del codo a la muñeca, inclinado beta; lo mueve el servo ANTEBRAZO a través de
      la palanca 002 y la biela 003a, así que beta depende solo de ese servo y no del brazo;
    - de la muñeca al punto de agarre, un tramo que no gira (la pinza 012 siempre horizontal).
La BASE gira todo eso alrededor del eje vertical.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, NamedTuple

from .config import Config, cargar

ARTICULACIONES_BRAZO = ("BASE", "BRAZO", "ANTEBRAZO")  # el GRIPPER no cambia la posición del punto de agarre


@dataclass(frozen=True)
class Geometria:
    """Medidas del robot en mm y conversión de los ángulos de los servos."""

    # Medidas de las piezas reales: ejes de las articulaciones en el ensamblaje de los STL
    # (dinamica/datos/poses_onshape.json y dinamica/datos/piezas/), los mismos D1, L1, L2, OFF_X, OFF_Z y
    # OFF_Y de dinamica/modelo.py. tests/test_cinematica.py los vuelve a medir sobre las piezas.
    hombro_sobre_plato: float = 30.4   # eje del hombro sobre el pie de la torre 001, donde apoya en el plato (65,9 - 35,5)
    brazo: float = 80.009              # hombro -> codo, pieza 004 (L1)
    antebrazo: float = 79.988          # codo -> muñeca (unión 005 con la pinza 012), pieza 005 (L2)
    pinza_adelante: float = 51.593     # muñeca -> punto de agarre, hacia adelante (OFF_X)
    pinza_abajo: float = 19.606        # muñeca -> punto de agarre, hacia abajo (-OFF_Z)
    pinza_lado: float = -1.93          # el punto de agarre queda 1,9 mm a la derecha del eje de la base (OFF_Y)

    # Cara del plato giratorio donde apoya la torre, sobre la mesa. La base del robot real no tiene archivo (y no
    # usa el plato 011 del MK1): es BASE_REAL.alto + platoLuz + platoAlto - platoBorde de interfaz/src/tres/brazo.ts
    # (47 + 1 + 18 - 3), estimados de las fotos del 5 dic 2026 (error de unos 3 mm). Cambiarlo cuando se mida con
    # regla, igual que allá.
    plato_sobre_mesa: float = 63.0

    # Ángulo del servo en cada postura de referencia. Deben ser los mismos de interfaz/src/tres/brazo.ts
    # (un test lo comprueba): si la maqueta 3D se corrige para que coincida con el brazo real, cambiar aquí también.
    base_al_frente: float = 90         # BASE con la pinza mirando al frente (+X)
    brazo_vertical: float = 90         # BRAZO con el brazo 004 vertical
    antebrazo_horizontal: float = 175  # ANTEBRAZO con el antebrazo 005 paralelo a la mesa (estimado en el robot real
                                       # el 9 dic 2026: con 180 quedaba casi horizontal; medir con escuadra)

    # Sentido de giro de los servos del hombro: +1 si al subir los grados el BRAZO se inclina hacia atrás y la
    # pinza sube con el ANTEBRAZO; -1 si va al revés. Visto en el robot real el 9 dic 2026 (videollamada, no medido
    # con transportador): al subir los grados el BRAZO se inclina hacia ADELANTE (la maqueta lo echaba atrás), así que
    # va en -1; el ANTEBRAZO gira como se suponía (con BRAZO y ANTEBRAZO en 100 la pinza llega abajo), así que va en 1.
    # Se cambian igual en interfaz/src/tres/brazo.ts y VistaPlano.tsx. Como quedan distintos, el ángulo real del codo
    # depende de la SUMA ANTEBRAZO + BRAZO, y ese es el límite del codo en el firmware, el simulador y config.py.
    sentido_brazo: int = -1
    sentido_antebrazo: int = 1

    def __post_init__(self):
        if self.sentido_brazo not in (1, -1) or self.sentido_antebrazo not in (1, -1):
            raise ValueError("sentido_brazo y sentido_antebrazo deben valer 1 o -1")

    @property
    def alto_hombro(self) -> float:
        """Altura del eje del hombro sobre la mesa."""
        return self.plato_sobre_mesa + self.hombro_sobre_plato

    @property
    def reposo(self) -> dict[str, float]:
        """Ángulos de la postura de referencia: al frente, brazo vertical y antebrazo horizontal."""
        return {"BASE": self.base_al_frente, "BRAZO": self.brazo_vertical, "ANTEBRAZO": self.antebrazo_horizontal}


GEOMETRIA = Geometria()
LEJOS_MM = 10_000  # más allá de 10 m ni se calcula: evita desbordes con números enormes


class Punto(NamedTuple):
    x: float
    y: float
    z: float

    def __str__(self) -> str:
        return f"X {self.x:.1f} · Y {self.y:.1f} · Z {self.z:.1f} mm"


class FueraDeAlcance(ValueError):
    """El punto no se alcanza sin salirse de los límites: no hay ángulos que se puedan mandar."""


@dataclass(frozen=True)
class Solucion:
    pose: dict[str, int]   # BASE, BRAZO y ANTEBRAZO en grados enteros del servo, dentro de los límites
    pedido: Punto
    alcanzado: Punto       # dónde queda la pinza con esos ángulos (el firmware solo acepta grados enteros)

    @property
    def error_mm(self) -> float:
        return math.dist(self.pedido, self.alcanzado)


# ------------------------------------------------------------------ directa
def directa(pose: Mapping[str, float], geo: Geometria = GEOMETRIA) -> Punto:
    """Dónde queda el punto de agarre con estos ángulos de BASE, BRAZO y ANTEBRAZO (grados del servo)."""
    faltan = [a for a in ARTICULACIONES_BRAZO if a not in pose]
    if faltan:
        raise ValueError(f"Faltan los ángulos de {', '.join(faltan)}")
    giro = math.radians(_numero(pose["BASE"], "El ángulo de BASE") - geo.base_al_frente)
    alfa = math.radians(geo.sentido_brazo * (_numero(pose["BRAZO"], "El ángulo de BRAZO") - geo.brazo_vertical) + 90)
    beta = math.radians(geo.sentido_antebrazo * (_numero(pose["ANTEBRAZO"], "El ángulo de ANTEBRAZO") - geo.antebrazo_horizontal))
    # En el plano del brazo: r es la distancia horizontal desde el eje de la base y z la altura.
    r = geo.brazo * math.cos(alfa) + geo.antebrazo * math.cos(beta) + geo.pinza_adelante
    z = geo.alto_hombro + geo.brazo * math.sin(alfa) + geo.antebrazo * math.sin(beta) - geo.pinza_abajo
    # La base gira ese plano, que va corrido pinza_lado del eje.
    x = r * math.cos(giro) - geo.pinza_lado * math.sin(giro)
    y = r * math.sin(giro) + geo.pinza_lado * math.cos(giro)
    return Punto(x, y, z)


# ------------------------------------------------------------------ inversa
def inversa(x: float, y: float, z: float, config: Config | None = None, geo: Geometria = GEOMETRIA,
            actual: Mapping[str, float] | None = None) -> Solucion:
    """Ángulos que llevan el punto de agarre a (x, y, z), dentro de los límites de calibracion.json.

    Revisa los límites de cada articulación y el del codo (ANTEBRAZO + BRAZO). Si el punto no se alcanza,
    lanza FueraDeAlcance con el motivo. Si hay dos maneras de llegar, elige la más cercana a `actual`.
    """
    pedido = Punto(*(_numero(v, "X, Y y Z") for v in (x, y, z)))
    config = config or cargar()
    donde = f"No llego a ({pedido.x:.4g}, {pedido.y:.4g}, {pedido.z:.4g}) mm"
    if max(abs(v) for v in pedido) > LEJOS_MM:
        raise FueraDeAlcance(f"{donde}: está demasiado lejos.")
    if pedido.z < 0:
        raise FueraDeAlcance(f"{donde}: está debajo de la mesa (Z es la altura sobre la mesa).")

    # Giro de la base: el plano del brazo pasa a pinza_lado del eje, así que se corrige un poco el ángulo.
    d2 = pedido.x * pedido.x + pedido.y * pedido.y
    if d2 <= geo.pinza_lado * geo.pinza_lado:
        raise FueraDeAlcance(f"{donde}: está sobre el eje de giro de la base.")
    r = math.sqrt(d2 - geo.pinza_lado * geo.pinza_lado)
    giro = math.atan2(pedido.y, pedido.x) - math.atan2(geo.pinza_lado, r)
    base = math.degrees(giro) + geo.base_al_frente

    # Dos palos en el plano: del hombro a la muñeca (u adelante, v arriba).
    u = r - geo.pinza_adelante
    v = pedido.z - geo.alto_hombro + geo.pinza_abajo
    distancia = math.hypot(u, v)
    l1, l2 = geo.brazo, geo.antebrazo
    if distancia > l1 + l2:
        raise FueraDeAlcance(
            f"{donde}: está demasiado lejos. Del hombro a la muñeca habría {distancia:.0f} mm y el brazo "
            f"estirado llega a {l1 + l2:.0f} mm.")
    if distancia < abs(l1 - l2):
        raise FueraDeAlcance(f"{donde}: está pegado al hombro.")

    # Teorema del coseno: ángulo entre brazo y antebrazo. Hay dos soluciones (codo arriba y codo abajo).
    coseno = max(-1.0, min(1.0, (distancia * distancia - l1 * l1 - l2 * l2) / (2 * l1 * l2)))
    candidatas = []
    for signo in (-1, 1):
        gamma = signo * math.acos(coseno)  # beta - alfa
        alfa = math.atan2(v, u) - math.atan2(l2 * math.sin(gamma), l1 + l2 * math.cos(gamma))
        beta = alfa + gamma
        grados = {
            "BASE": _al_recorrido(base),
            "BRAZO": _al_recorrido(geo.brazo_vertical + geo.sentido_brazo * (math.degrees(alfa) - 90)),
            "ANTEBRAZO": _al_recorrido(geo.antebrazo_horizontal + geo.sentido_antebrazo * math.degrees(beta)),
        }
        pose = {a: round(g) for a, g in grados.items()}  # el firmware solo acepta grados enteros
        codo = config.codo.valor(grados["BRAZO"], grados["ANTEBRAZO"])
        fuera_del_codo = max(0.0, config.codo.min - codo, codo - config.codo.max)
        candidatas.append((pose, _problemas(pose, config), fuera_del_codo))

    validas = [pose for pose, problemas, _ in candidatas if not problemas]
    if validas:
        if actual is not None:
            validas.sort(key=lambda p: sum(abs(p[a] - float(actual[a])) for a in ARTICULACIONES_BRAZO if a in actual))
        pose = validas[0]
        return Solucion(pose, pedido, directa(pose, geo))
    # Para el aviso, la manera de llegar que menos se sale del codo (la otra suele ser imposible de por sí).
    _, problemas, _ = min(candidatas, key=lambda c: (c[2], len(c[1])))
    raise FueraDeAlcance(f"{donde}: {' '.join(problemas)}")


def _problemas(pose: dict[str, int], config: Config) -> list[str]:
    """Qué límites rompería esta pose (vacío si se puede mandar)."""
    problemas = []
    for art in ARTICULACIONES_BRAZO:
        lim = config.articulaciones[art]
        if not lim.min <= pose[art] <= lim.max:
            problemas.append(f"{art} tendría que ir a {pose[art]}° y su rango es {lim.min}..{lim.max}°.")
    codo = config.codo
    if not codo.permite(pose["BRAZO"], pose["ANTEBRAZO"]):
        problemas.append(
            f"ANTEBRAZO más BRAZO quedaría en {codo.valor(pose['BRAZO'], pose['ANTEBRAZO']):g} y debe estar entre "
            f"{codo.min} y {codo.max}: las piezas chocarían (límite del codo).")
    return problemas


def _numero(valor, que: str) -> float:
    """Convierte a float, o ValueError en español si no es un número finito."""
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        numero = math.nan
    if not math.isfinite(numero):
        raise ValueError(f"{que} deben ser números" if "," in que else f"{que} debe ser un número")
    return numero


def _al_recorrido(grados: float) -> float:
    """De las vueltas equivalentes del mismo ángulo, la más cercana al recorrido del servo (0 a 180°):
    así, si no se alcanza, el aviso dice algo razonable."""
    return 90 + (grados - 90 + 180) % 360 - 180

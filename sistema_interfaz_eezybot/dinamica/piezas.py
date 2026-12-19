"""Propiedades de masa de las piezas impresas, calculadas desde sus mallas STL.

Volumen, centro de masa y tensor de inercia de un sólido cerrado por triángulos, con el método de
integrales de superficie de D. Eberly, "Polyhedral Mass Properties (Revisited)" (Geometric Tools).
Las mallas están en milímetros, en el sistema propio de cada pieza; poses_onshape.json las ubica en
el ensamblaje (postura de reposo).
"""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DATOS = Path(__file__).parent / "datos"

# Ajustes en Z (mm) que usa el modelo de Webots para dejar dedos y engranajes bajo la placa 012.
AJUSTE_Z_MM = {"013": -5.6, "014": -5.6, "015": -5.5, "016": -7.5}


def cargar_parametros() -> dict:
    return json.loads((DATOS / "parametros.json").read_text(encoding="utf-8"))


def leer_stl(ruta: Path) -> np.ndarray:
    """Triángulos (n, 3, 3) de un STL binario."""
    b = ruta.read_bytes()
    n = struct.unpack("<I", b[80:84])[0]
    dt = np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")])
    return np.frombuffer(b[84:84 + 50 * n], dtype=dt)["v"].reshape(-1, 3, 3).astype(float)


def propiedades_malla(tri: np.ndarray) -> tuple[float, np.ndarray, np.ndarray]:
    """Volumen, centro de masa y tensor de inercia en el centro de masa, para densidad 1.

    Método de Eberly: integrales de x, y, z, x², ..., xy, ... sobre el sólido con el teorema de la
    divergencia, triángulo por triángulo. Unidades de entrada: las de la malla.
    """
    v0, v1, v2 = tri[:, 0], tri[:, 1], tri[:, 2]
    d = np.cross(v1 - v0, v2 - v0)

    def sub(w0, w1, w2):
        t0 = w0 + w1
        f1 = t0 + w2
        t1 = w0 * w0
        t2 = t1 + w1 * t0
        f2 = t2 + w2 * f1
        f3 = w0 * t1 + w1 * t2 + w2 * f2
        g0 = f2 + w0 * (f1 + w0)
        g1 = f2 + w1 * (f1 + w1)
        g2 = f2 + w2 * (f1 + w2)
        return f1, f2, f3, g0, g1, g2

    fx = sub(v0[:, 0], v1[:, 0], v2[:, 0])
    fy = sub(v0[:, 1], v1[:, 1], v2[:, 1])
    fz = sub(v0[:, 2], v1[:, 2], v2[:, 2])
    i = np.zeros(10)
    i[0] = np.sum(d[:, 0] * fx[0])
    i[1] = np.sum(d[:, 0] * fx[1])
    i[2] = np.sum(d[:, 1] * fy[1])
    i[3] = np.sum(d[:, 2] * fz[1])
    i[4] = np.sum(d[:, 0] * fx[2])
    i[5] = np.sum(d[:, 1] * fy[2])
    i[6] = np.sum(d[:, 2] * fz[2])
    i[7] = np.sum(d[:, 0] * (v0[:, 1] * fx[3] + v1[:, 1] * fx[4] + v2[:, 1] * fx[5]))
    i[8] = np.sum(d[:, 1] * (v0[:, 2] * fy[3] + v1[:, 2] * fy[4] + v2[:, 2] * fy[5]))
    i[9] = np.sum(d[:, 2] * (v0[:, 0] * fz[3] + v1[:, 0] * fz[4] + v2[:, 0] * fz[5]))
    i *= np.array([1 / 6, 1 / 24, 1 / 24, 1 / 24, 1 / 60, 1 / 60, 1 / 60, 1 / 120, 1 / 120, 1 / 120])

    vol = i[0]
    if vol < 0:  # normales hacia dentro
        return propiedades_malla(tri[:, ::-1])
    c = i[1:4] / vol
    ixx = i[5] + i[6] - vol * (c[1] ** 2 + c[2] ** 2)
    iyy = i[4] + i[6] - vol * (c[2] ** 2 + c[0] ** 2)
    izz = i[4] + i[5] - vol * (c[0] ** 2 + c[1] ** 2)
    ixy = -(i[7] - vol * c[0] * c[1])
    iyz = -(i[8] - vol * c[1] * c[2])
    ixz = -(i[9] - vol * c[2] * c[0])
    tensor = np.array([[ixx, ixy, ixz], [ixy, iyy, iyz], [ixz, iyz, izz]])
    return vol, c, tensor


def pose_mundo(clave: str, poses: dict) -> np.ndarray:
    """Matriz 4x4 (metros) de la pieza en el ensamblaje de reposo."""
    m = np.array(poses[clave], float).reshape(4, 4)
    m[2, 3] += AJUSTE_Z_MM.get(clave, 0.0) / 1000.0
    return m


@dataclass
class Masa:
    """Un sólido rígido en la postura de reposo, en el sistema del mundo (SI)."""
    nombre: str
    masa: float            # kg
    centro: np.ndarray     # m, mundo, postura de reposo
    inercia: np.ndarray    # kg m², en el centro de masa, ejes del mundo, postura de reposo
    volumen_cm3: float = 0.0
    origen: str = "CAD"


def caja(nombre: str, masa: float, centro, lados_m, origen: str) -> Masa:
    a, b, c = lados_m
    inercia = masa / 12.0 * np.diag([b * b + c * c, a * a + c * c, a * a + b * b])
    return Masa(nombre, masa, np.asarray(centro, float), inercia, a * b * c * 1e6, origen)


def masas_piezas(parametros: dict | None = None) -> dict[str, Masa]:
    """Masa, centro e inercia de cada pieza impresa del brazo, ubicada en la postura de reposo."""
    p = parametros or cargar_parametros()
    poses = json.loads((DATOS / "poses_onshape.json").read_text())
    relleno = p["pla"].get("relleno_por_pieza", {})
    medidas = p.get("masas_medidas_g", {})
    salida = {}
    for clave in poses:
        if clave == "010":  # la base va fija a la mesa: no se mueve
            continue
        tri = leer_stl(DATOS / "piezas" / f"eba_{clave[:3]}.stl") / 1000.0
        vol, c, tensor = propiedades_malla(tri)
        rho = p["pla"]["densidad_g_cm3"] * relleno.get(clave, p["pla"]["factor_relleno"]) * 1000.0  # kg/m³ efectiva
        m = rho * vol
        inercia = rho * tensor
        origen = "CAD"
        if medidas.get(clave):
            escala = medidas[clave] / 1000.0 / m
            m, inercia, origen = m * escala, inercia * escala, "balanza"
        pose = pose_mundo(clave, poses)
        r = pose[:3, :3]
        salida[clave] = Masa(clave, m, r @ c + pose[:3, 3], r @ inercia @ r.T, vol * 1e6, origen)
    return salida


def masas_servos(parametros: dict, puntos: dict) -> dict[str, Masa]:
    """Servos SG90 que se mueven con el brazo, modelados como cajas macizas.

    - Brazo y antebrazo: atornillados a la torre 001, a cada lado del hombro (giran solo con la base).
    - Gripper: vertical sobre el soporte 012, con el eje hacia abajo en el engranaje 015 (viaja
      con la pinza).
    El servo de la base queda dentro de la base fija y no cuenta.
    """
    s = parametros["servo"]
    medidas = parametros.get("masas_medidas_g", {})
    lados = np.array(s["caja_mm"]) / 1000.0
    hombro = puntos["S"]

    def masa(nombre):
        g = medidas.get(nombre)
        return (g if g else s["masa_g"]) / 1000.0, ("balanza" if g else "hoja de datos")

    salida = {}
    for nombre, lado in (("servo_brazo", -1), ("servo_antebrazo", 1)):
        m, origen = masa(nombre)
        # cuerpo dentro de la torre, eje horizontal (y) en el hombro saliendo por la placa 009;
        # el cuerpo queda 6 mm bajo el eje (el eje del SG90 no está centrado en la caja)
        centro = np.array([hombro[0], lado * 0.013, hombro[2] - 0.006])
        salida[nombre] = caja(nombre, m, centro, (lados[1], lados[2], lados[0]), origen)
    m, origen = masa("servo_gripper")
    eje = puntos["eje_gripper"]
    # eje vertical en el engranaje 015; el cuerpo queda encima, sobre la placa del soporte
    centro = eje + np.array([0.0, 0.0, 0.004 + lados[2] / 2])
    salida["servo_gripper"] = caja("servo_gripper", m, centro, (lados[0], lados[1], lados[2]), origen)
    return salida

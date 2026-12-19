"""Modelo dinámico del EEZYbotARM MK1 completo (4 GDL): M(q), C(q, q̇), G(q) y dinámica inversa.

Coordenadas generalizadas (las que mueven los cuatro servos), en radianes:
    q1  giro de la base (eje vertical)
    q2  alfa: ángulo del brazo principal 004 respecto a la horizontal (servo del brazo)
    q3  beta: ángulo del brazo horizontal 005 respecto a la horizontal. Lo fija el servo del
        antebrazo a través del paralelogramo palanca 002 - biela 003a, así que d(beta) es igual al
        giro del servo: el torque en q3 es el que hace ese servo.
    q4  giro de cada dedo de la pinza (eje vertical)

El ángulo q3 de la tabla D-H de la práctica anterior es beta - alfa (ver `a_dh`).

El EEZYbot es una cadena cerrada: tres paralelogramos (bielas 003a, 003b, 003c y triángulo 006)
mantienen la pinza horizontal. Cada pieza gira un ángulo absoluto que es combinación lineal de
(alfa, beta), por eso todas las piezas, incluidas las bielas, se escriben como un árbol de
bisagras con ángulos relativos lineales en q. Con eso los Jacobianos son exactos y las ecuaciones
(1) a (4) de la guía se aplican sobre las 4 coordenadas independientes (Spong, cap. 7, ejemplo del
mecanismo de cinco barras / paralelogramo).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np

from .piezas import DATOS, Masa, cargar_parametros, masas_piezas, masas_servos, pose_mundo

G0 = 9.81
GRAVEDAD = np.array([0.0, 0.0, -G0])
EJE_PLANO = np.array([0.0, -1.0, 0.0])   # ángulo positivo: el brazo sube (de +x hacia +z)
EJE_Z = np.array([0.0, 0.0, 1.0])

# Postura de reposo del ensamblaje de Onshape (rad)
ALFA0 = np.radians(72.0)
BETA0 = -0.087377
Q_REPOSO = np.array([0.0, ALFA0, BETA0, 0.0])

# Geometría D-H de la práctica anterior (m)
D1, L1, L2 = 0.065900, 0.080009, 0.079988
OFF_X, OFF_Z, OFF_Y = 0.051593, -0.019606, -0.001930


def puntos_articulacion() -> dict[str, np.ndarray]:
    """Ejes de las bisagras en la postura de reposo (m, mundo), medidos en el ensamblaje."""
    poses = json.loads((DATOS / "poses_onshape.json").read_text())

    def punto(k, local_mm):
        m = pose_mundo(k, poses)
        return m[:3, :3] @ (np.array(local_mm) / 1000.0) + m[:3, 3]

    pivote_d = punto("012", [20.56, 3.58, 0])
    return {
        "BASE": np.array([0.0, 0.0, 0.0355]),
        "S": punto("004", [7.57, 0, 7.57]),       # hombro
        "EL": punto("004", [87.54, 0, 5.07]),     # codo
        "L": punto("002", [5.05, 6.56, 0]),       # extremo de la palanca 002
        "E": punto("001", [50, 5.41, 47.63]),     # oreja trasera de la torre
        "C": punto("006", [0, 52.68, 6.23]),      # vértice del triángulo 006
        "F": punto("005", [122.57, 7.57, 0]),     # unión 005 - soporte de pinza
        "PD": pivote_d,                           # pivote del dedo derecho
        "PI": punto("012", [20.56, 21.68, 0]),    # pivote del dedo izquierdo
        "eje_gripper": np.array([pivote_d[0], pivote_d[1], 0.111]),
    }


@dataclass
class Cuerpo:
    nombre: str
    padre: int | None
    ancla: str
    eje: np.ndarray
    coef: np.ndarray      # ángulo relativo = coef · q + desfase
    desfase: float
    masas: list[Masa] = field(default_factory=list)


def _cuerpos() -> list[Cuerpo]:
    a0, b0 = ALFA0, BETA0

    def c(*v):
        return np.array(v, float)

    # (nombre, padre, ancla, eje, coef, desfase). Ángulos absolutos en el plano del brazo:
    # 004, 003a, 003b giran d_alfa; 002, 005, 003c giran d_beta; 006 y la pinza no giran.
    return [
        Cuerpo("torreta", None, "BASE", EJE_Z, c(1, 0, 0, 0), 0.0),
        Cuerpo("brazo_004", 0, "S", EJE_PLANO, c(0, 1, 0, 0), -a0),
        Cuerpo("palanca_002", 0, "S", EJE_PLANO, c(0, 0, 1, 0), -b0),
        Cuerpo("biela_003b", 0, "E", EJE_PLANO, c(0, 1, 0, 0), -a0),
        Cuerpo("biela_003a", 2, "L", EJE_PLANO, c(0, 1, -1, 0), -a0 + b0),
        Cuerpo("brazo_005", 1, "EL", EJE_PLANO, c(0, -1, 1, 0), a0 - b0),
        Cuerpo("triangulo_006", 1, "EL", EJE_PLANO, c(0, -1, 0, 0), a0),
        Cuerpo("biela_003c", 6, "C", EJE_PLANO, c(0, 0, 1, 0), -b0),
        Cuerpo("pinza_012", 5, "F", EJE_PLANO, c(0, 0, -1, 0), b0),
        Cuerpo("dedo_derecho", 8, "PD", EJE_Z, c(0, 0, 0, 1), 0.0),
        Cuerpo("dedo_izquierdo", 8, "PI", EJE_Z, c(0, 0, 0, -1), 0.0),
    ]


# Qué pieza va en qué cuerpo
PIEZAS_EN = {
    "torreta": ["011", "001", "009a", "009b", "servo_brazo", "servo_antebrazo"],
    "brazo_004": ["004"], "palanca_002": ["002"], "biela_003b": ["003b"], "biela_003a": ["003a"],
    "brazo_005": ["005"], "triangulo_006": ["006"], "biela_003c": ["003c"],
    "pinza_012": ["012", "servo_gripper"],
    "dedo_derecho": ["013", "015"], "dedo_izquierdo": ["014", "016"],
}

# Articulación del brazo a la que se asocia cada pieza en la Tabla 1 (la que la pone en movimiento)
ARTICULACION_DE = {
    "torreta": 1, "brazo_004": 2, "biela_003b": 2, "triangulo_006": 2,
    "palanca_002": 3, "biela_003a": 3, "brazo_005": 3, "biela_003c": 3, "pinza_012": 3,
    "dedo_derecho": 4, "dedo_izquierdo": 4,
}


def _rot(eje, ang):
    x, y, z = eje
    c, s, v = np.cos(ang), np.sin(ang), 1 - np.cos(ang)
    return np.array([[c + x * x * v, x * y * v - z * s, x * z * v + y * s],
                     [y * x * v + z * s, c + y * y * v, y * z * v - x * s],
                     [z * x * v - y * s, z * y * v + x * s, c + z * z * v]])


def tcp_dh(q) -> np.ndarray:
    """Punto de agarre con la fórmula cerrada de la práctica anterior (q en coordenadas de este modelo)."""
    q1, alfa, beta = q[0], q[1], q[2]
    r = L1 * np.cos(alfa) + L2 * np.cos(beta) + OFF_X
    z = D1 + L1 * np.sin(alfa) + L2 * np.sin(beta) + OFF_Z
    return np.array([r * np.cos(q1) - OFF_Y * np.sin(q1), r * np.sin(q1) + OFF_Y * np.cos(q1), z])


def a_dh(q) -> np.ndarray:
    """Convierte (q1, alfa, beta, q4) a las variables D-H de la práctica anterior (q3 = beta - alfa)."""
    return np.array([q[0], q[1], q[2] - q[1], q[3]])


def desde_dh(q_dh) -> np.ndarray:
    return np.array([q_dh[0], q_dh[1], q_dh[2] + q_dh[1], q_dh[3]])


class Brazo:
    """Modelo de cuerpos rígidos del brazo completo, con una carga opcional en la pinza."""

    def __init__(self, parametros: dict | None = None, carga_kg: float = 0.0):
        self.p = parametros or cargar_parametros()
        self.puntos = puntos_articulacion()
        todas = masas_piezas(self.p) | masas_servos(self.p, self.puntos)
        self.cuerpos = _cuerpos()
        for cu in self.cuerpos:
            cu.masas = [todas[k] for k in PIEZAS_EN[cu.nombre]]
        self.tcp0 = tcp_dh(Q_REPOSO)
        self.carga_kg = carga_kg
        if carga_kg > 0:  # masa puntual en el punto de agarre
            self.cuerpos[8].masas.append(Masa("carga", carga_kg, self.tcp0.copy(), np.zeros((3, 3)), 0.0, "carga"))
        self.n = 4

    # ---------- cinemática de todos los cuerpos ----------
    def poses(self, q):
        """Para cada cuerpo: (R, t) del desplazamiento desde la postura de reposo, más el eje y el
        punto de cada bisagra de su cadena (en el mundo, configuración q)."""
        q = np.asarray(q, float)
        salida = []
        for cu in self.cuerpos:
            ang = cu.coef @ q + cu.desfase
            a0 = self.puntos[cu.ancla]
            if cu.padre is None:
                rp, tp, cadena = np.eye(3), np.zeros(3), []
            else:
                rp, tp, cadena = salida[cu.padre]
            eje = rp @ cu.eje
            punto = rp @ a0 + tp
            rr = _rot(cu.eje, ang)
            r = rp @ rr
            t = rp @ (a0 - rr @ a0) + tp
            salida.append((r, t, cadena + [(eje, punto, cu.coef)]))
        return salida

    def tcp(self, q):
        r, t, _ = self.poses(q)[8]
        return r @ self.tcp0 + t

    def _jacobianos(self, q):
        """Lista de (masa, c, I_mundo, Jv, Jw) de cada sólido, con Jacobianos exactos."""
        out = []
        for (r, t, cadena), cu in zip(self.poses(q), self.cuerpos):
            jw = np.zeros((3, self.n))
            for eje, _, coef in cadena:
                jw += np.outer(eje, coef)
            for m in cu.masas:
                c = r @ m.centro + t
                jv = np.zeros((3, self.n))
                for eje, punto, coef in cadena:
                    jv += np.outer(np.cross(eje, c - punto), coef)
                out.append((m, c, r @ m.inercia @ r.T, jv, jw))
        return out

    # ---------- dinámica ----------
    def M(self, q):
        """Matriz de inercia, ecuación (2): sum m Jvᵀ Jv + Jwᵀ R I Rᵀ Jw."""
        mat = np.zeros((self.n, self.n))
        for m, _, i_mundo, jv, jw in self._jacobianos(q):
            mat += m.masa * jv.T @ jv + jw.T @ i_mundo @ jw
        return mat

    def G(self, q):
        """Vector gravitacional, ecuación (3): -sum Jvᵀ m g."""
        g = np.zeros(self.n)
        for m, _, _, jv, _ in self._jacobianos(q):
            g -= jv.T @ (m.masa * GRAVEDAD)
        return g

    def energia_potencial(self, q):
        return sum(m.masa * G0 * c[2] for m, c, _, _, _ in self._jacobianos(q))

    def energia_cinetica(self, q, qd):
        qd = np.asarray(qd, float)
        return 0.5 * qd @ self.M(q) @ qd

    def dM(self, q, h=1e-6):
        """Derivadas parciales dM/dq_k (diferencias centrales sobre la M exacta)."""
        q = np.asarray(q, float)
        d = np.zeros((self.n, self.n, self.n))
        for k in range(self.n):
            e = np.zeros(self.n)
            e[k] = h
            d[:, :, k] = (self.M(q + e) - self.M(q - e)) / (2 * h)
        return d

    def christoffel(self, q):
        """c_ijk de la ecuación (4)."""
        d = self.dM(q)  # d[i, j, k] = dM_ij / dq_k
        return 0.5 * (d + d.transpose(0, 2, 1) - d.transpose(2, 1, 0))

    def C(self, q, qd):
        """Matriz de Coriolis/centrífuga: C_ij = sum_k c_ijk q̇_k."""
        return np.einsum("ijk,k->ij", self.christoffel(q), np.asarray(qd, float))

    def tau(self, q, qd, qdd):
        """Dinámica inversa: τ = M q̈ + C q̇ + G."""
        qd, qdd = np.asarray(qd, float), np.asarray(qdd, float)
        return self.M(q) @ qdd + self.C(q, qd) @ qd + self.G(q)

    def aceleracion(self, q, qd, tau):
        """Dinámica directa (para comprobar el modelo): q̈ = M⁻¹(τ - C q̇ - G)."""
        return np.linalg.solve(self.M(q), np.asarray(tau) - self.C(q, qd) @ qd - self.G(q))

    # ---------- datos para la Tabla 1 ----------
    def solidos(self):
        """(cuerpo, articulación, Masa) de todos los sólidos móviles en reposo."""
        return [(cu.nombre, ARTICULACION_DE[cu.nombre], m) for cu in self.cuerpos for m in cu.masas]


def dentro_de_limites(q, p: dict | None = None) -> tuple[bool, str]:
    p = p or cargar_parametros()
    lim = p["limites_grados"]
    g = np.degrees(q)
    pruebas = [("q1", g[0]), ("q2", g[1]), ("q3", g[2]), ("q3_menos_q2", g[2] - g[1]), ("q4", g[3])]
    for nombre, v in pruebas:
        lo, hi = lim[nombre]
        if not lo - 1e-9 <= v <= hi + 1e-9:
            return False, f"{nombre} = {v:.1f} fuera de [{lo}, {hi}]"
    return True, "OK"

"""Modelo cinematico del EEZYbotARM MK1 (4 GDL: base, hombro, codo y pinza).

Convenciones (todas las longitudes en metros, angulos en radianes):
  q1  giro de la base (eje vertical)
  q2  angulo del brazo principal 004 respecto a la horizontal
  q3  angulo relativo del brazo horizontal 005 respecto al 004   (beta = q2 + q3 es su angulo absoluto)
  q4  apertura de cada dedo de la pinza (no cambia la posicion del punto de agarre)

El paralelogramo (bielas 003 + triangulo 006) mantiene la pinza horizontal, por eso la ultima
articulacion de la cadena DH es pasiva: theta4 = -(q2 + q3) + PHI4.
Las medidas salen del ensamblaje de Onshape (tools/poses_onshape.json -> kinematica.py).
"""
import math

import numpy as np

# --- geometria (medida en el ensamblaje de Onshape) ---
D1 = 0.065900      # altura del eje del hombro sobre el apoyo de la base
L1 = 0.080009      # brazo principal 004: hombro -> codo
L2 = 0.079988      # brazo horizontal 005: codo -> union con la pinza
OFF_X = 0.051593   # punto de agarre (TCP) respecto a la union 005-pinza, hacia delante
OFF_Z = -0.019606  # ... y hacia abajo
OFF_Y = -0.001930  # desfase lateral del TCP respecto al plano del brazo
A4 = math.hypot(OFF_X, OFF_Z)          # longitud del "eslabon" pasivo pinza
PHI4 = math.atan2(OFF_Z, OFF_X)        # su inclinacion fija respecto a la horizontal

# --- limites articulares (los mismos que usa el controlador de Webots) ---
LIM = {
    "q1": (math.radians(-110), math.radians(110)),
    "q2": (math.radians(35), math.radians(125)),       # alfa
    "beta": (math.radians(-75), math.radians(35)),     # beta = q2 + q3
    "q3": (math.radians(-160), math.radians(-10)),     # los dos brazos no pueden plegarse ni alinearse del todo
    "q4": (math.radians(-3), math.radians(25)),
}
HOME = (0.0, math.radians(72.0), math.radians(-5.006 - 72.0))  # postura del ensamblaje de Onshape


def tabla_dh(q):
    """Filas (theta, d, a, alpha) de la convencion DH estandar."""
    q1, q2, q3 = q[:3]
    return [
        (q1, D1, 0.0, math.pi / 2),
        (q2, 0.0, L1, 0.0),
        (q3, 0.0, L2, 0.0),
        (-(q2 + q3) + PHI4, -OFF_Y, A4, 0.0),   # articulacion pasiva (paralelogramo)
    ]


def matriz_dh(theta, d, a, alpha):
    ct, st, ca, sa = math.cos(theta), math.sin(theta), math.cos(alpha), math.sin(alpha)
    return np.array([[ct, -st * ca, st * sa, a * ct],
                     [st, ct * ca, -ct * sa, a * st],
                     [0, sa, ca, d],
                     [0, 0, 0, 1.0]])


def directa(q, todas=False):
    """Cinematica directa: devuelve T04 (o la lista T01, T02, T03, T04)."""
    T = np.eye(4)
    lista = []
    for fila in tabla_dh(q):
        T = T @ matriz_dh(*fila)
        lista.append(T.copy())
    return lista if todas else T


def tcp(q):
    return directa(q)[:3, 3]


def tcp_cerrada(q):
    """Misma posicion con la formula cerrada (sirve para comprobar la tabla DH)."""
    q1, q2, q3 = q[:3]
    r = L1 * math.cos(q2) + L2 * math.cos(q2 + q3) + OFF_X
    z = D1 + L1 * math.sin(q2) + L2 * math.sin(q2 + q3) + OFF_Z
    return np.array([r * math.cos(q1) - OFF_Y * math.sin(q1), r * math.sin(q1) + OFF_Y * math.cos(q1), z])


def dentro_limites(q):
    q1, q2, q3 = q[:3]
    b = q2 + q3
    return (LIM["q1"][0] - 1e-9 <= q1 <= LIM["q1"][1] + 1e-9 and LIM["q2"][0] - 1e-9 <= q2 <= LIM["q2"][1] + 1e-9
            and LIM["beta"][0] - 1e-9 <= b <= LIM["beta"][1] + 1e-9 and LIM["q3"][0] - 1e-9 <= q3 <= LIM["q3"][1] + 1e-9)


def inversa(p, codo="arriba"):
    """Cinematica inversa geometrica. Devuelve (q1, q2, q3) o None si el punto no es alcanzable.
    Tambien devuelve el motivo cuando falla."""
    x, y, z = p
    d2 = x * x + y * y - OFF_Y ** 2
    if d2 < 0:
        return None, "el punto esta dentro del desfase lateral de la pinza"
    r = math.sqrt(d2)
    q1 = math.atan2(y, x) - math.atan2(OFF_Y, r)
    # centro de la union 005-pinza (la pinza siempre horizontal)
    u, v = r - OFF_X, z - OFF_Z - D1
    D = math.hypot(u, v)
    if D > L1 + L2:
        return None, f"fuera de alcance: hace falta {D * 1000:.1f} mm y el brazo llega a {(L1 + L2) * 1000:.1f} mm"
    if D < abs(L1 - L2) + 1e-6:
        return None, "demasiado cerca del hombro"
    c3 = (D * D - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    s3 = math.sqrt(max(0.0, 1 - c3 * c3))
    q3 = math.atan2(-s3 if codo == "arriba" else s3, c3)
    q2 = math.atan2(v, u) - math.atan2(L2 * math.sin(q3), L1 + L2 * math.cos(q3))
    q = (q1, q2, q3)
    if not dentro_limites(q):
        return None, ("fuera de los limites articulares: q1=%.1f, q2=%.1f, q3=%.1f (beta=%.1f) grados"
                      % (math.degrees(q1), math.degrees(q2), math.degrees(q3), math.degrees(q2 + q3)))
    return q, "alcanzable"


def jacobiano(q):
    """Jacobiano de posicion 3x3 (dp/dq1, dp/dq2, dp/dq3) en forma analitica."""
    q1, q2, q3 = q[:3]
    s1, c1 = math.sin(q1), math.cos(q1)
    r = L1 * math.cos(q2) + L2 * math.cos(q2 + q3) + OFF_X
    dr2 = -L1 * math.sin(q2) - L2 * math.sin(q2 + q3)
    dr3 = -L2 * math.sin(q2 + q3)
    dz2 = L1 * math.cos(q2) + L2 * math.cos(q2 + q3)
    dz3 = L2 * math.cos(q2 + q3)
    return np.array([[-r * s1 - OFF_Y * c1, dr2 * c1, dr3 * c1],
                     [r * c1 - OFF_Y * s1, dr2 * s1, dr3 * s1],
                     [0.0, dz2, dz3]])


def jacobiano_numerico(q, h=1e-6):
    J = np.zeros((3, 3))
    for i in range(3):
        a, b = list(q[:3]), list(q[:3])
        a[i] += h
        b[i] -= h
        J[:, i] = (tcp(a) - tcp(b)) / (2 * h)
    return J


def det_jacobiano(q):
    """det J = -L1*L2*sin(q3)*r  (r = distancia horizontal del TCP al eje de la base)."""
    return float(np.linalg.det(jacobiano(q)))


def manipulabilidad(q):
    J = jacobiano(q)
    return math.sqrt(max(0.0, np.linalg.det(J @ J.T)))


def apertura_pinza(q4):
    """Separacion entre las almohadillas de los dedos (m) para un angulo de dedo q4."""
    return 2 * 0.0371 * math.sin(q4) - 0.00088


# --- trayectorias (perfiles de tiempo s(t) entre 0 y 1) ---
def cubica(t, T):
    s = np.clip(t / T, 0, 1)
    return 3 * s ** 2 - 2 * s ** 3, (6 * s - 6 * s ** 2) / T, (6 - 12 * s) / T ** 2


def quintica(t, T):
    s = np.clip(t / T, 0, 1)
    return (10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5, (30 * s ** 2 - 60 * s ** 3 + 30 * s ** 4) / T,
            (60 * s - 180 * s ** 2 + 120 * s ** 3) / T ** 2)


def trapezoidal(t, T, f_acel=0.25):
    """Perfil trapezoidal de velocidad: acelera durante f_acel*T, crucero y frena igual."""
    ta = f_acel * T
    vmax = 1.0 / (T - ta)
    a = vmax / ta
    t = np.clip(np.asarray(t, float), 0, T)
    s = np.where(t < ta, 0.5 * a * t ** 2,
                 np.where(t < T - ta, 0.5 * a * ta ** 2 + vmax * (t - ta), 1 - 0.5 * a * (T - t) ** 2))
    v = np.where(t < ta, a * t, np.where(t < T - ta, vmax, a * (T - t)))
    ac = np.where(t < ta, a, np.where(t < T - ta, 0.0, -a))
    return s, v, ac


PERFILES = {"cubica": cubica, "quintica": quintica, "trapezoidal": trapezoidal}


def trayectoria_articular(q_ini, q_fin, T, perfil="quintica", dt=0.01):
    """Interpola en el espacio articular: q(t) = q_ini + (q_fin - q_ini) * s(t)."""
    t = np.arange(0, T + dt / 2, dt)
    s, sd, sdd = PERFILES[perfil](t, T)
    dq = np.array(q_fin) - np.array(q_ini)
    return t, np.array(q_ini) + np.outer(s, dq), np.outer(sd, dq), np.outer(sdd, dq)


def trayectoria_por_puntos(puntos, tiempos, perfil="quintica", dt=0.01):
    """Une varios tramos (punto inicial -> intermedios -> objetivo -> final), parando en cada punto."""
    qs = []
    for p in puntos:
        q, motivo = inversa(p)
        if q is None:
            raise ValueError(f"punto {p} no alcanzable: {motivo}")
        qs.append(np.array(q))
    T_all, Q, QD, QDD = [], [], [], []
    t0 = 0.0
    for i, T in enumerate(tiempos):
        t, q, qd, qdd = trayectoria_articular(qs[i], qs[i + 1], T, perfil, dt)
        if i:
            t, q, qd, qdd = t[1:], q[1:], qd[1:], qdd[1:]
        T_all.append(t + t0)
        Q.append(q)
        QD.append(qd)
        QDD.append(qdd)
        t0 += T
    return np.concatenate(T_all), np.vstack(Q), np.vstack(QD), np.vstack(QDD), qs

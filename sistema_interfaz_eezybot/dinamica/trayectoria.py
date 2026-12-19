"""Trayectorias quínticas coordinadas, ecuaciones (5) a (7) de la guía.

Todas las articulaciones usan la misma duración T, así empiezan y terminan juntas. El polinomio
10s³ - 15s⁴ + 6s⁵ arranca y termina con velocidad y aceleración cero.
"""
from __future__ import annotations

import numpy as np


def quintica(q0, qf, T: float, t):
    """Posición, velocidad y aceleración (mismas unidades que q0/qf, por s y por s²).

    q0, qf: vectores de n articulaciones; t: vector de instantes. Devuelve arreglos (len(t), n).
    """
    q0, qf = np.asarray(q0, float), np.asarray(qf, float)
    s = np.clip(np.asarray(t, float) / T, 0.0, 1.0)[:, None]
    dq = (qf - q0)[None, :]
    q = q0 + dq * (10 * s**3 - 15 * s**4 + 6 * s**5)
    qd = dq / T * (30 * s**2 - 60 * s**3 + 30 * s**4)
    qdd = dq / T**2 * (60 * s - 180 * s**2 + 120 * s**3)
    return q, qd, qdd


def picos_teoricos(q0, qf, T: float):
    """Máximos analíticos: |q̇| = 1.875 |Δq|/T (en s = 0.5) y |q̈| = 5.7735 |Δq|/T² (en s = 0.5 ± √3/6)."""
    dq = np.abs(np.asarray(qf, float) - np.asarray(q0, float))
    return 1.875 * dq / T, (10 * np.sqrt(3) / 3) * dq / T**2


def instantes(T: float, paso: float):
    n = int(round(T / paso))
    return np.linspace(0.0, T, n + 1)

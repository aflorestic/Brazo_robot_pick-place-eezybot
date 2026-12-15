"""Sesión 3 SIMULADA: calibración de potenciómetros (Tabla 5) y error de seguimiento (Tabla 6).

No son mediciones. Reemplazan a la Sesión 3 hasta que se ejecute con el brazo real, y se
identifican como simuladas en el informe. Cada efecto viene de un dato citado o de un supuesto
declarado:

  Servo SG90 (TowerPro, s.f.)
    - retraso de primer orden con constante de tiempo de 60 ms (supuesto; del orden de la velocidad
      nominal de 0,1 s/60°) y velocidad máxima de 600 °/s (0,1 s/60°);
    - zona muerta de 10 µs de pulso = 10 / (1900 / 180) ≈ 0,95° (±0,47°);
    - caída estática por gravedad: el control interno es proporcional, así que se supone que da el
      torque de parada (0,177 N m) con 10° de error; caída = G(q) / (0,177 N m / 10°), con G(q) del
      modelo dinámico de la Sesión 2.
  Potenciómetro y ADC (Arduino, s.f.-a)
    - potenciómetro de 270°, no linealidad de ±1,5 % del recorrido (supuesto típico de carbón),
      convertidor de 10 bits (0-1023) y ruido de ±0,6 LSB;
    - calibración de dos puntos con transportador (error de lectura σ = 0,3°).

Uso:  .venv/bin/python -m dinamica simular3
Escribe en dinamica/resultados/sesion3_simulada/ y no toca lab/calibracion_lab.json.
"""
from __future__ import annotations

import sys

import numpy as np

from ..comun import carpeta, guardar_csv
from ..modelo import Brazo
from ..piezas import cargar_parametros
from ..trayectoria import quintica

RECORRIDO = 270.0           # grados del potenciómetro
NO_LINEAL = 0.015           # fracción del recorrido
RUIDO_LSB = 0.6
TAU_S = 0.060               # s
VEL_MAX = 600.0             # °/s
ZONA_MUERTA = 0.475         # ° (media zona muerta)
GRADOS_TORQUE_PLENO = 10.0  # ° de error con los que el servo da su torque de parada
PASO = 0.02
# Sensor A (brazo, q2) y B (antebrazo, q3): ángulo de la articulación en el que el cursor queda al centro
CENTRO = {"A": 80.0, "B": -20.0}
PUNTOS = {"A": [40, 60, 80, 100, 120], "B": [-60, -40, -20, 0, 20]}


def adc_ideal(sensor, q, rng=None, n=1):
    """Lectura del ADC para el ángulo real q (grados), con no linealidad, cuantización y ruido."""
    x = (np.asarray(q, float) - CENTRO[sensor]) / RECORRIDO           # -0,5 .. 0,5
    x = x + NO_LINEAL * np.sin(2 * np.pi * x)                          # no linealidad (nula en el centro y bordes)
    v = 511.5 + 1023.0 * x
    if rng is not None:
        v = v + rng.normal(0, RUIDO_LSB, np.shape(v) + ((n,) if n > 1 else ())).mean(axis=-1) if n > 1 \
            else v + rng.normal(0, RUIDO_LSB, np.shape(v))
    return np.clip(np.round(v), 0, 1023)


def calibrar(rng, d):
    filas, cal = [], {}
    for s, pts in PUNTOS.items():
        # El operador lee q en el transportador, pero el ángulo real difiere en su error de lectura
        real = {q: q + rng.normal(0, 0.3) for q in pts}
        adc = {q: float(np.mean([adc_ideal(s, real[q], rng) for _ in range(20)])) for q in pts}
        lo, hi = min(pts), max(pts)
        c = {"q_min": lo, "q_max": hi, "adc_min": adc[lo], "adc_max": adc[hi]}
        cal[s] = c
        for q in pts:
            est = c["q_min"] + (adc[q] - c["adc_min"]) / (c["adc_max"] - c["adc_min"]) * (c["q_max"] - c["q_min"])
            filas.append([s, q, adc[q], est, est - q, "extremo" if q in (lo, hi) else "intermedio"])
    guardar_csv(d / "tabla5_calibracion.csv",
                ["sensor", "angulo_conocido_grados", "adc", "angulo_estimado_grados", "error_grados", "tipo"], filas)
    return cal


def paso_servo(real, orden, gravedad_Nm, tp, dt):
    """Ángulo del servo después de dt segundos con esa orden (grados) y ese peso (N m)."""
    e = orden - gravedad_Nm / (tp / GRADOS_TORQUE_PLENO) - real
    if abs(e) <= ZONA_MUERTA:
        return real
    v = (e - (ZONA_MUERTA if e > 0 else -ZONA_MUERTA)) / TAU_S
    return real + min(max(v, -VEL_MAX), VEL_MAX) * dt


def servo(ref, gravedad_Nm, tp, dt):
    """Respuesta simulada de un servo SG90 a la referencia ref (grados)."""
    real = np.empty_like(ref)
    real[0] = ref[0] - gravedad_Nm[0] / (tp / GRADOS_TORQUE_PLENO)
    for i in range(1, len(ref)):
        real[i] = paso_servo(real[i - 1], ref[i - 1], gravedad_Nm[i - 1], tp, dt)
    return real


def main():
    p = cargar_parametros()
    tr = p["trayectoria"]
    tp = p["servo"]["torque_parada_kgfcm"] * 9.80665 / 100.0
    d = carpeta("sesion3_simulada")
    ens = carpeta("sesion3_simulada/ensayos")
    rng = np.random.default_rng(2026)
    cal = calibrar(rng, d)

    def a_grados(s, adc):
        c = cal[s]
        return c["q_min"] + (adc - c["adc_min"]) / (c["adc_max"] - c["adc_min"]) * (c["q_max"] - c["q_min"])

    for carga in p["carga_util_g"]:
        brazo = Brazo(p, carga_kg=carga / 1000.0)
        for T in tr["duraciones_s"]:
            t = np.arange(0, T + 0.5 + 1e-9, PASO)
            ref, _, _ = quintica(tr["q0_grados"], tr["qf_grados"], T, t)
            g = np.array([brazo.G(np.radians(q)) for q in ref])
            reales = [servo(ref[:, j], g[:, j], tp, PASO) for j in (1, 2)]
            for ensayo in (1, 2, 3):
                med = [a_grados(s, adc_ideal(s, r, rng)) for s, r in zip("AB", reales)]
                filas = [[int(round(t[k] * 1000)), *ref[k], med[0][k], med[1][k]] for k in range(len(t))]
                guardar_csv(ens / f"T{T:g}s_carga{carga:g}g_ensayo{ensayo}.csv",
                            ["tiempo_ms", "ref1", "ref2", "ref3", "ref4", "medida2", "medida3"], filas)
    print(f"Calibración simulada en {d / 'tabla5_calibracion.csv'}")
    from .analizar import main as analizar
    sys.argv = ["analizar", str(ens), "--salida", "sesion3_simulada"]
    analizar()


if __name__ == "__main__":
    main()

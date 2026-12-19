"""Actividad 9: error de seguimiento en las dos articulaciones instrumentadas (Tabla 6).

Lee los CSV de la guía (tiempo_ms,ref1..ref4,medida2,medida3), grafica referencia y medición
superpuestas y el error e = q_ref - q_med, y calcula RMSE y error máximo (ecuación 8). Si hay
varios ensayos de la misma condición, reporta media y desviación estándar.

Uso:  .venv/bin/python -m dinamica analizar [carpeta_con_csv]
      (por defecto dinamica/resultados/sesion3/ensayos)
El nombre del archivo debe tener la forma T<seg>s_carga<g>g_ensayo<n>.csv (lo crea `capturar`).
"""
from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

from ..comun import COLORES, carpeta, estilo, guardar_csv

PATRON = re.compile(r"T([\d.]+)s_carga([\d.]+)g_ensayo(\d+)\.csv$")


def errores(ref, med):
    e = ref - med
    return e, float(np.sqrt(np.mean(e**2))), float(np.abs(e).max())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("carpeta", nargs="?", type=Path)
    ap.add_argument("--salida", default="sesion3")
    a = ap.parse_args()
    origen = a.carpeta or carpeta("sesion3/ensayos")
    archivos = sorted(f for f in origen.glob("*.csv") if PATRON.search(f.name))
    if not archivos:
        raise SystemExit(f"No hay ensayos en {origen}")
    d = carpeta(a.salida)
    plt = estilo()
    grupos = defaultdict(list)
    for f in archivos:
        T, carga, ensayo = PATRON.search(f.name).groups()
        datos = np.genfromtxt(f, delimiter=",", names=True)
        t = datos["tiempo_ms"] / 1000.0
        ea, rmse_a, max_a = errores(datos["ref2"], datos["medida2"])
        eb, rmse_b, max_b = errores(datos["ref3"], datos["medida3"])
        grupos[(float(T), float(carga))].append((rmse_a, rmse_b, max_a, max_b))

        fig, ejes = plt.subplots(2, 2, figsize=(10, 5.5), sharex=True, constrained_layout=True)
        for col, (ref, med, e, nombre, color) in enumerate((
                (datos["ref2"], datos["medida2"], ea, "Brazo (q2), sensor A", COLORES[1]),
                (datos["ref3"], datos["medida3"], eb, "Antebrazo (q3), sensor B", COLORES[2]))):
            ejes[0, col].plot(t, ref, color="black", lw=1.2, label="referencia")
            ejes[0, col].plot(t, med, color=color, lw=1.2, label="medida (potenciómetro)")
            ejes[0, col].set_title(nombre)
            ejes[0, col].set_ylabel("ángulo (°)")
            ejes[0, col].legend()
            ejes[1, col].plot(t, e, color=color, lw=1)
            ejes[1, col].axhline(0, color="black", lw=0.6)
            ejes[1, col].set_ylabel("error e = ref - med (°)")
            ejes[1, col].set_xlabel("t (s)")
        fig.suptitle(f"{f.stem}: RMSE A {rmse_a:.2f}°, B {rmse_b:.2f}°; máx A {max_a:.2f}°, B {max_b:.2f}°")
        fig.savefig(d / f"error_{f.stem}.png")
        plt.close(fig)

    filas = []
    print("Tabla 6 (grados): condición, RMSE A, RMSE B, máx A, máx B  [media ± desv. si hay repeticiones]")
    for (T, carga), vals in sorted(grupos.items(), key=lambda k: (-k[0][0], k[0][1])):
        v = np.array(vals)
        media, desv = v.mean(axis=0), (v.std(axis=0, ddof=1) if len(v) > 1 else np.zeros(4))
        filas.append([T, carga, len(v), *media, *desv])
        print(f"  T={T:g} s, carga {carga:g} g, n={len(v)}: " +
              ", ".join(f"{m:.2f}±{s:.2f}" for m, s in zip(media, desv)))
    guardar_csv(d / "tabla6_error.csv",
                ["duracion_s", "carga_g", "ensayos", "RMSE_A", "RMSE_B", "max_A", "max_B",
                 "desv_RMSE_A", "desv_RMSE_B", "desv_max_A", "desv_max_B"], filas)
    print(f"Gráficas y tabla en {d}")


if __name__ == "__main__":
    main()

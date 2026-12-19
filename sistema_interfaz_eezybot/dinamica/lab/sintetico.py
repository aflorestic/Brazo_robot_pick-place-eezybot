"""Datos SINTÉTICOS para probar calibrar/analizar sin el brazo. No son mediciones.

Imita un servo con retraso de primer orden (constante de tiempo 60 ms), un potenciómetro de 10 bits
con ruido y un pequeño error de calibración. Sirve solo para comprobar que la cadena de análisis
funciona y para mostrar en el informe el formato de las gráficas.

Uso:  .venv/bin/python -m dinamica sintetico
Escribe en dinamica/resultados/ejemplo_sintetico/.
"""
from __future__ import annotations

import numpy as np

from ..comun import carpeta, guardar_csv
from ..piezas import cargar_parametros
from ..trayectoria import quintica


def main():
    p = cargar_parametros()
    tr = p["trayectoria"]
    d = carpeta("ejemplo_sintetico/ensayos")
    rng = np.random.default_rng(3)
    tau_servo = {0: 0.06, 20: 0.075}
    for T in tr["duraciones_s"]:
        for carga in p["carga_util_g"]:
            for ensayo in (1, 2, 3):
                t = np.arange(0, T + 0.5 + 1e-9, 0.02)
                ref, _, _ = quintica(tr["q0_grados"], tr["qf_grados"], T, t)
                real = np.empty_like(ref)
                real[0] = ref[0]
                a = 0.02 / tau_servo[carga]
                for k in range(1, len(t)):
                    real[k] = real[k - 1] + a * (ref[k - 1] - real[k - 1])
                real[:, 1] -= 0.6 + 0.01 * carga   # la gravedad "hunde" un poco el brazo
                real[:, 2] -= 0.4 + 0.02 * carga
                lsb = 270 / 1023                    # potenciómetro de 270° en 10 bits
                med = np.round((real[:, 1:3] + rng.normal(0, 0.3, (len(t), 2))) / lsb) * lsb
                filas = [[int(round(t[k] * 1000)), *ref[k], *med[k]] for k in range(len(t))]
                guardar_csv(d / f"T{T:g}s_carga{carga:g}g_ensayo{ensayo}.csv",
                            ["tiempo_ms", "ref1", "ref2", "ref3", "ref4", "medida2", "medida3"], filas)
    print(f"Ensayos sintéticos en {d}")


if __name__ == "__main__":
    main()

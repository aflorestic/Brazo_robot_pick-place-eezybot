"""Sesión 2: verificación del modelo (Actividad 4), trayectorias (Tabla 3) y dinámica inversa (Tabla 4).

Uso:  .venv/bin/python -m dinamica sesion2
Escribe en dinamica/resultados/sesion2/.
"""
from __future__ import annotations

import numpy as np

from .comun import COLORES, CORTOS, NOMBRES, carpeta, estilo, guardar_csv
from .modelo import Brazo, dentro_de_limites
from .piezas import cargar_parametros
from .sesion1 import torque_parada
from .trayectoria import instantes, picos_teoricos, quintica


def verificar_modelo(p, d):
    """Actividad 4: M simétrica y definida positiva, τ = G en reposo, Ṁ - 2C antisimétrica,
    G = ∂P/∂q y conservación de energía en caída libre (τ = 0)."""
    brazo = Brazo(p)
    rng = np.random.default_rng(7)
    lim = p["limites_grados"]
    filas, peor = [], {"asimetria": 0, "min_eig": np.inf, "tau_G": 0, "antisim": 0, "grad": 0}
    n = 0
    while n < 50:
        q = np.radians([rng.uniform(*lim["q1"]), rng.uniform(*lim["q2"]), rng.uniform(*lim["q3"]),
                        rng.uniform(*lim["q4"])])
        if not dentro_de_limites(q, p)[0]:
            continue
        n += 1
        qd = rng.normal(0, 1.0, 4)
        M = brazo.M(q)
        peor["asimetria"] = max(peor["asimetria"], np.abs(M - M.T).max() / np.abs(M).max())
        peor["min_eig"] = min(peor["min_eig"], np.linalg.eigvalsh(M).min())
        peor["tau_G"] = max(peor["tau_G"], np.abs(brazo.tau(q, np.zeros(4), np.zeros(4)) - brazo.G(q)).max())
        Md = np.einsum("ijk,k->ij", brazo.dM(q), qd)
        N = Md - 2 * brazo.C(q, qd)
        peor["antisim"] = max(peor["antisim"], np.abs(N + N.T).max() / max(np.abs(Md).max(), 1e-12))
        h = 1e-6
        dP = np.array([(brazo.energia_potencial(q + e) - brazo.energia_potencial(q - e)) / (2 * h)
                       for e in np.eye(4) * h])
        peor["grad"] = max(peor["grad"], np.abs(dP - brazo.G(q)).max())

    # Caída libre 0.3 s desde la postura A con RK4: la energía total debe conservarse.
    q = np.radians(p["configuraciones"]["A"]["q_grados"])
    qd = np.zeros(4)
    dt, pasos = 0.0005, 600

    def f(x):
        return np.concatenate([x[4:], brazo.aceleracion(x[:4], x[4:], np.zeros(4))])

    x = np.concatenate([q, qd])
    e0 = brazo.energia_cinetica(q, qd) + brazo.energia_potencial(q)
    deriva = 0.0
    for _ in range(pasos):
        k1 = f(x); k2 = f(x + dt / 2 * k1); k3 = f(x + dt / 2 * k2); k4 = f(x + dt * k3)
        x = x + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        e = brazo.energia_cinetica(x[:4], x[4:]) + brazo.energia_potencial(x[:4])
        deriva = max(deriva, abs(e - e0))
    caida = brazo.energia_potencial(q) - brazo.energia_potencial(x[:4])

    filas = [
        ["M(q) simétrica: max |M - Mᵀ| / max |M|", peor["asimetria"], "≈ 0"],
        ["M(q) definida positiva: menor autovalor (kg m²)", peor["min_eig"], "> 0"],
        ["τ(q, 0, 0) - G(q): máximo (N m)", peor["tau_G"], "= 0"],
        ["Ṁ - 2C antisimétrica: max |N + Nᵀ| relativo", peor["antisim"], "≈ 0"],
        ["G(q) - ∂P/∂q: máximo (N m)", peor["grad"], "≈ 0"],
        ["Caída libre 0.3 s: energía potencial liberada (J)", caida, "referencia"],
        ["Caída libre 0.3 s: deriva máxima de energía total (J)", deriva, "≪ liberada"],
    ]
    guardar_csv(d / "verificacion_modelo.csv", ["prueba", "valor", "esperado"], filas)
    return filas


def simular(p, T: float, carga_g: float):
    tr = p["trayectoria"]
    q0, qf = np.radians(tr["q0_grados"]), np.radians(tr["qf_grados"])
    t = instantes(T, tr["paso_s"])
    q, qd, qdd = quintica(q0, qf, T, t)
    brazo = Brazo(p, carga_kg=carga_g / 1000.0)
    tau = np.array([brazo.tau(q[k], qd[k], qdd[k]) for k in range(len(t))])
    grav = np.array([brazo.G(q[k]) for k in range(len(t))])
    for k in range(len(t)):
        ok, motivo = dentro_de_limites(q[k], p)
        assert ok, f"la trayectoria sale de los límites en t = {t[k]:.2f} s: {motivo}"
    return t, q, qd, qdd, tau, grav


def grafica_caso(t, q, qd, qdd, tau, grav, titulo, ruta):
    plt = estilo()
    fig, ejes = plt.subplots(4, 4, figsize=(11, 8), sharex=True, constrained_layout=True)
    filas = [(np.degrees(q), "posición (°)"), (np.degrees(qd), "velocidad (°/s)"),
             (np.degrees(qdd), "aceleración (°/s²)"), (tau * 1000, "torque (mN·m)")]
    for i, (datos, etiqueta) in enumerate(filas):
        for j in range(4):
            ax = ejes[i, j]
            ax.plot(t, datos[:, j], color=COLORES[j], lw=1.6)
            if i == 3:
                ax.plot(t, grav[:, j] * 1000, color="black", lw=0.8, ls="--", label="solo gravedad G(q)")
            if i == 0:
                ax.set_title(NOMBRES[j], fontsize=9)
            if j == 0:
                ax.set_ylabel(etiqueta)
            if i == 3:
                ax.set_xlabel("t (s)")
    ejes[3, 1].legend(fontsize=7)
    fig.suptitle(titulo)
    fig.savefig(ruta)
    plt.close(fig)


def main():
    p = cargar_parametros()
    d = carpeta("sesion2")
    tp = torque_parada(p)

    verif = verificar_modelo(p, d)
    print("Verificación del modelo (Actividad 4)")
    for nombre, valor, esperado in verif:
        print(f"  {nombre}: {valor:.3e}  (esperado {esperado})")

    tr = p["trayectoria"]
    filas3 = [[j + 1, CORTOS[j], tr["q0_grados"][j], tr["qf_grados"][j], T]
              for T in tr["duraciones_s"] for j in range(4)]
    guardar_csv(d / "tabla3_trayectoria.csv", ["articulacion", "nombre", "q0_grados", "qf_grados", "duracion_s"], filas3)

    filas4, resumen = [], []
    for T in tr["duraciones_s"]:
        vmax, amax = picos_teoricos(tr["q0_grados"], tr["qf_grados"], T)
        for carga_g in p["carga_util_g"]:
            t, q, qd, qdd, tau, grav = simular(p, T, carga_g)
            nombre = f"T{T:g}s_carga{carga_g:g}g"
            grafica_caso(t, q, qd, qdd, tau, grav,
                         f"Trayectoria quíntica, T = {T:g} s, carga útil {carga_g:g} g", d / f"graficas_{nombre}.png")
            guardar_csv(d / f"simulacion_{nombre}.csv",
                        ["t_s"] + [f"q{j+1}_grados" for j in range(4)] + [f"qd{j+1}_grados_s" for j in range(4)]
                        + [f"qdd{j+1}_grados_s2" for j in range(4)] + [f"tau{j+1}_Nm" for j in range(4)],
                        [[t[k], *np.degrees(q[k]), *np.degrees(qd[k]), *np.degrees(qdd[k]), *tau[k]]
                         for k in range(len(t))])
            for j in range(4):
                v = np.abs(np.degrees(qd[:, j])).max()
                a = np.abs(np.degrees(qdd[:, j])).max()
                tm = np.abs(tau[:, j]).max()
                inercial = np.abs(tau[:, j] - grav[:, j]).max()
                filas4.append([T, carga_g, j + 1, CORTOS[j], v, a, tm, inercial, tm / tp * 100, vmax[j], amax[j]])
            resumen.append((T, carga_g, np.abs(tau).max(axis=0)))
    guardar_csv(d / "tabla4_simulacion.csv",
                ["duracion_s", "carga_g", "articulacion", "nombre", "qd_max_grados_s", "qdd_max_grados_s2",
                 "tau_max_Nm", "parte_dinamica_max_Nm", "uso_torque_parada_pct",
                 "qd_max_teorico", "qdd_max_teorico"], filas4)

    # Comparación de torques máximos por condición
    plt = estilo()
    fig, ax = plt.subplots(figsize=(7, 3.2), constrained_layout=True)
    etiquetas = [f"T={T:g} s\n{c:g} g" for T, c, _ in resumen]
    x = np.arange(len(resumen))
    for j in range(4):
        ax.bar(x + (j - 1.5) * 0.2, [r[2][j] * 1000 for r in resumen], 0.2, color=COLORES[j], label=CORTOS[j])
    ax.set_xticks(x, etiquetas)
    ax.set_ylabel("|τ| máximo (mN·m)")
    ax.legend(ncol=4)
    fig.savefig(d / "torque_maximo_por_condicion.png")
    plt.close(fig)

    print("Tabla 4: |q̇|max (°/s)  |q̈|max (°/s²)  |τ|max (N m)")
    for f in filas4:
        print(f"  T={f[0]:<4g} carga={f[1]:<3g} {f[3]:<10} {f[4]:8.1f} {f[5]:9.1f} {f[6]:.4f} (dinámica {f[7]:.5f})")
    print(f"Resultados en {d}")


if __name__ == "__main__":
    main()

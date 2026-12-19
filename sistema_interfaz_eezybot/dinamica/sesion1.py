"""Sesión 1: caracterización de los eslabones (Tabla 1) y torques gravitacionales (Tabla 2).

Uso:  .venv/bin/python -m dinamica sesion1
Escribe en dinamica/resultados/sesion1/.
"""
from __future__ import annotations

import numpy as np

from .comun import COLORES, CORTOS, carpeta, estilo, guardar_csv
from .modelo import Brazo, dentro_de_limites
from .piezas import cargar_parametros

DESCRIPCION = {
    "011": "Plato giratorio", "001": "Torre (soporte de servos)", "009a": "Placa de servo",
    "009b": "Placa de servo", "servo_brazo": "Servo SG90 del brazo", "servo_antebrazo": "Servo SG90 del antebrazo",
    "004": "Brazo principal", "003b": "Biela trasera", "006": "Triángulo (codo)",
    "002": "Palanca del antebrazo", "003a": "Biela motriz", "005": "Brazo horizontal",
    "003c": "Biela delantera", "012": "Soporte de pinza", "servo_gripper": "Servo SG90 del gripper",
    "013": "Dedo derecho", "015": "Engranaje motriz", "014": "Dedo izquierdo", "016": "Engranaje conducido",
}
TRANSMISION = {
    1: "SG90 directo al plato 011 (1:1)",
    2: "SG90 directo al brazo 004 (1:1)",
    3: "SG90 -> palanca 002 -> paralelogramo 003a (1:1 en beta)",
    4: "SG90 -> engranajes 015/016 (1:1, dedos opuestos)",
}


def torque_parada(p) -> float:
    s = p["servo"]
    return s["torque_parada_kgfcm"] * 9.80665 / 100.0  # N m


def tabla1(brazo: Brazo, d):
    filas = []
    for cuerpo, art, m in brazo.solidos():
        ip = np.linalg.eigvalsh(m.inercia)
        filas.append([art, m.nombre, DESCRIPCION.get(m.nombre, m.nombre), cuerpo, m.masa, m.origen,
                      *m.centro, *ip, m.inercia[0, 0], m.inercia[1, 1], m.inercia[2, 2],
                      m.inercia[0, 1], m.inercia[0, 2], m.inercia[1, 2]])
    guardar_csv(d / "tabla1_piezas.csv",
                ["articulacion", "pieza", "descripcion", "cuerpo", "masa_kg", "origen_masa",
                 "cx_m", "cy_m", "cz_m", "I1_kgm2", "I2_kgm2", "I3_kgm2",
                 "Ixx_kgm2", "Iyy_kgm2", "Izz_kgm2", "Ixy_kgm2", "Ixz_kgm2", "Iyz_kgm2"], filas)

    # Resumen por articulación: masa que pone en movimiento, su centro de masa y la inercia que ve
    # su eje en reposo (elemento diagonal M_ii, que incluye todo lo que mueve).
    q = brazo.p["configuraciones"]["A"]["q_grados"]
    M = brazo.M(np.radians(q))
    resumen = []
    for j in range(4):
        # base: todo lo móvil; brazo: 004, 003b, 006; antebrazo: 002, 003a, 005, 003c, pinza y dedos
        grupo = {0: (1, 2, 3, 4), 1: (2,), 2: (3, 4), 3: (4,)}[j]
        sol = [m for _, a, m in brazo.solidos() if a in grupo]
        masa = sum(m.masa for m in sol)
        cm = sum(m.masa * m.centro for m in sol) / masa
        resumen.append([j + 1, CORTOS[j], masa, *cm, M[j, j], TRANSMISION[j + 1]])
    guardar_csv(d / "tabla1_resumen.csv",
                ["articulacion", "nombre", "masa_movil_kg", "cx_m", "cy_m", "cz_m",
                 "inercia_eje_Mii_kgm2", "motor_transmision"], resumen)
    return resumen


def tabla2(p, d):
    tp = torque_parada(p)
    filas, por_carga = [], {}
    for carga_g in p["carga_util_g"]:
        brazo = Brazo(p, carga_kg=carga_g / 1000.0)
        g = {}
        for nombre, cfg in p["configuraciones"].items():
            q = np.radians(cfg["q_grados"])
            ok, motivo = dentro_de_limites(q, p)
            assert ok, f"configuración {nombre}: {motivo}"
            g[nombre] = brazo.G(q)
            # comprobación de la actividad 4: con q̇ = 0 y q̈ = 0, τ = G
            assert np.allclose(brazo.tau(q, np.zeros(4), np.zeros(4)), g[nombre], atol=1e-12)
        por_carga[carga_g] = g
        for j in range(4):
            vals = [g[k][j] for k in ("A", "B", "C")]
            maximo = max(abs(v) for v in vals)
            filas.append([carga_g, j + 1, CORTOS[j], *vals, maximo, tp, maximo / tp * 100.0,
                          (tp / maximo) if maximo > 1e-9 else float("inf")])
    guardar_csv(d / "tabla2_torque_gravitacional.csv",
                ["carga_g", "articulacion", "nombre", "A_Nm", "B_Nm", "C_Nm", "max_abs_Nm",
                 "torque_parada_SG90_Nm", "uso_porcentaje", "factor_seguridad"], filas)
    return por_carga, tp


def mapa_gravedad(p, d, tp):
    """Torque gravitacional de brazo y antebrazo en todo el espacio articular permitido."""
    plt = estilo()
    lim = p["limites_grados"]
    alfas = np.linspace(*lim["q2"], 61)
    betas = np.linspace(*lim["q3"], 61)
    fig, ejes = plt.subplots(1, 2, figsize=(9, 3.6), constrained_layout=True)
    maximos = {}
    for carga_g, estilo_linea in ((0, "-"),):
        brazo = Brazo(p, carga_kg=carga_g / 1000.0)
        for k, j in enumerate((1, 2)):
            z = np.full((len(betas), len(alfas)), np.nan)
            for a_i, a in enumerate(alfas):
                for b_i, b in enumerate(betas):
                    q = np.radians([0, a, b, 0])
                    if dentro_de_limites(q, p)[0]:
                        z[b_i, a_i] = brazo.G(q)[j]
            maximos[j] = np.nanmax(np.abs(z))
            im = ejes[k].contourf(alfas, betas, z * 1000, levels=16, cmap="viridis")
            fig.colorbar(im, ax=ejes[k], label="torque (mN·m)")
            ejes[k].set_title(f"{CORTOS[j]}: torque gravitacional sin carga")
            ejes[k].set_xlabel("q2 = alfa (grados)")
            ejes[k].set_ylabel("q3 = beta (grados)")
            for nombre, cfg in p["configuraciones"].items():
                ejes[k].plot(cfg["q_grados"][1], cfg["q_grados"][2], "o", color="white", mec="black")
                ejes[k].annotate(nombre, (cfg["q_grados"][1], cfg["q_grados"][2]), xytext=(4, 4),
                                 textcoords="offset points", color="white", fontweight="bold")
    fig.savefig(d / "mapa_torque_gravitacional.png")
    plt.close(fig)
    return maximos


def grafico_barras(por_carga, tp, d):
    plt = estilo()
    fig, ax = plt.subplots(figsize=(7, 3.4), constrained_layout=True)
    configs = ["A", "B", "C"]
    ancho = 0.13
    x = np.arange(len(configs))
    i = 0
    for carga_g, g in por_carga.items():
        for j in (1, 2):
            vals = [abs(g[c][j]) * 1000 for c in configs]
            ax.bar(x + (i - 1.5) * ancho, vals, ancho, color=COLORES[j],
                   alpha=1.0 if carga_g == 0 else 0.55,
                   label=f"{CORTOS[j]}, carga {carga_g} g", edgecolor="black", linewidth=0.4)
            i += 1
    ax.axhline(tp * 1000, color="crimson", ls="--", lw=1)
    ax.text(2.45, tp * 1000, "torque de parada SG90", color="crimson", va="bottom", ha="right")
    ax.set_xticks(x, [f"Config. {c}" for c in configs])
    ax.set_ylabel("|τ gravitacional| (mN·m)")
    ax.legend(ncol=2, fontsize=8)
    fig.savefig(d / "torque_gravitacional_configuraciones.png")
    plt.close(fig)


def dibujo_configuraciones(p, d):
    """Vista lateral del brazo (plano del brazo) en A, B y C, con los centros de masa."""
    plt = estilo()
    brazo = Brazo(p)
    fig, ejes = plt.subplots(1, 3, figsize=(10, 3.4), constrained_layout=True, sharey=True)
    for ax, (nombre, cfg) in zip(ejes, p["configuraciones"].items()):
        q = np.radians(cfg["q_grados"])
        qp = q.copy()
        qp[0] = 0.0  # se dibuja en el plano del brazo
        pts = brazo.puntos
        poses = brazo.poses(qp)

        def mundo(cuerpo_idx, punto):
            r, t, _ = poses[cuerpo_idx]
            return r @ punto + t

        s = pts["S"]
        el = mundo(1, pts["EL"])
        f = mundo(5, pts["F"])
        tcp = brazo.tcp(qp)
        ll = mundo(2, pts["L"])
        x_ = mundo(4, pts["L"] + (pts["EL"] - pts["S"]))
        for a, b, c in ((s, el, COLORES[1]), (x_, f, COLORES[2]), (f, tcp, "gray"), (s, ll, COLORES[2]),
                        (ll, x_, "gray")):
            ax.plot([a[0] * 1000, b[0] * 1000], [a[2] * 1000, b[2] * 1000], color=c, lw=3, solid_capstyle="round")
        for _, c_, _, _, _ in brazo._jacobianos(qp):
            ax.plot(c_[0] * 1000, c_[2] * 1000, ".", color="black", ms=3)
        ax.plot(tcp[0] * 1000, tcp[2] * 1000, "*", color="crimson", ms=9)
        ax.set_title(f"{nombre}: q = {cfg['q_grados'][:3]}°", fontsize=9)
        ax.set_aspect("equal")
        ax.set_xlabel("distancia horizontal (mm)")
        ax.set_xlim(-60, 200)
        ax.set_ylim(0, 230)
    ejes[0].set_ylabel("altura (mm)")
    fig.savefig(d / "configuraciones_ABC.png")
    plt.close(fig)


def main():
    p = cargar_parametros()
    d = carpeta("sesion1")
    brazo = Brazo(p)
    resumen = tabla1(brazo, d)
    por_carga, tp = tabla2(p, d)
    maximos = mapa_gravedad(p, d, tp)
    grafico_barras(por_carga, tp, d)
    dibujo_configuraciones(p, d)

    print("Tabla 1 (resumen por articulación)")
    for fila in resumen:
        print(f"  {fila[0]} {fila[1]:<10} masa {fila[2]*1000:6.1f} g  CM ({fila[3]*1000:6.1f}, {fila[4]*1000:6.1f}, "
              f"{fila[5]*1000:6.1f}) mm  M_ii {fila[6]:.3e} kg m²")
    print(f"Masa móvil total: {sum(m.masa for *_, m in brazo.solidos())*1000:.1f} g")
    print(f"Tabla 2 (N m)   torque de parada SG90 = {tp:.3f} N m")
    for carga_g, g in por_carga.items():
        print(f"  carga {carga_g} g")
        for j in range(4):
            print(f"    {CORTOS[j]:<10} A {g['A'][j]:+.4f}  B {g['B'][j]:+.4f}  C {g['C'][j]:+.4f}")
    print(f"Máximo en todo el espacio permitido, sin carga: brazo {maximos[1]:.4f} N m, antebrazo {maximos[2]:.4f} N m")
    print(f"Resultados en {d}")


if __name__ == "__main__":
    main()

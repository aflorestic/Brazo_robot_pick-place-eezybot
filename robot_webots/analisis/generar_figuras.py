"""Genera las figuras y tablas de la memoria tecnica a partir de modelo.py y de los datos de Webots.

Uso:  python analisis/generar_figuras.py      (crea analisis/figuras/*.png y analisis/datos/*.csv)
"""
import csv
import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import modelo as M  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(AQUI, "figuras")
DAT = os.path.join(AQUI, "datos")
os.makedirs(FIG, exist_ok=True)
os.makedirs(DAT, exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 150,
                     "axes.spines.top": False, "axes.spines.right": False, "savefig.bbox": "tight"})
C = {"q1": "#1f77b4", "q2": "#d62728", "q3": "#2ca02c", "azul": "#1565c0", "naranja": "#ef6c00", "gris": "#555"}
deg = np.degrees
rad = np.radians


def guardar(nombre):
    plt.savefig(os.path.join(FIG, nombre))
    plt.close()
    print("figura", nombre)


def puntos_plano(q):
    """Puntos del brazo en el plano (r, z): base, hombro, codo, union pinza, TCP."""
    q1, q2, q3 = q
    S = np.array([0.0, M.D1])
    E = S + M.L1 * np.array([math.cos(q2), math.sin(q2)])
    F = E + M.L2 * np.array([math.cos(q2 + q3), math.sin(q2 + q3)])
    T = F + np.array([M.OFF_X, M.OFF_Z])
    return np.array([[0, 0], S, E, F, T])


def dibujar_brazo(ax, q, color=C["azul"], etiqueta=None, alfa=1.0, mm=True):
    k = 1000 if mm else 1
    P = puntos_plano(q) * k
    ax.plot(P[:2, 0], P[:2, 1], color="#333", lw=6, alpha=alfa, solid_capstyle="round")
    ax.plot(P[1:4, 0], P[1:4, 1], color=color, lw=4, alpha=alfa, solid_capstyle="round", label=etiqueta)
    ax.plot(P[3:5, 0], P[3:5, 1], color=C["naranja"], lw=3, alpha=alfa)
    ax.plot(P[1:4, 0], P[1:4, 1], "o", color="white", mec="#222", ms=6, alpha=alfa)
    ax.plot(P[4, 0], P[4, 1], "*", color=C["naranja"], ms=12, alpha=alfa)


# ---------------------------------------------------------------- 1. esquema con sistemas de referencia
def fig_marcos():
    q = M.HOME
    Ts = M.directa(q, todas=True)
    fig = plt.figure(figsize=(11, 5))
    ax = fig.add_subplot(1, 2, 1)
    dibujar_brazo(ax, q)
    P = puntos_plano(q) * 1000
    # ejes x_i en el plano (r, z) de cada marco
    for i, (T, nombre) in enumerate(zip([np.eye(4)] + Ts, ["{0}", "{1}", "{2}", "{3}", "{4}=TCP"])):
        o = T[:3, 3] * 1000
        x = T[:3, 0]
        z = T[:3, 2]
        org = np.array([math.hypot(o[0], o[1]) if i else 0.0, o[2]])
        if i == 0:
            org = np.array([0, 0])
        ax.annotate("", org + 22 * np.array([x[0], x[2]]), org, arrowprops=dict(arrowstyle="->", color="red", lw=1.6))
        if abs(z[2]) > 0.5:
            ax.annotate("", org + 22 * np.array([z[0], z[2]]), org, arrowprops=dict(arrowstyle="->", color="blue", lw=1.6))
        ax.text(org[0] + 4, org[1] - 12, nombre, fontsize=9, weight="bold")
    ax.text(P[1, 0] - 30, P[1, 1] / 2, "d1 = 65.9", fontsize=8, color=C["gris"])
    ax.text((P[1, 0] + P[2, 0]) / 2 - 38, (P[1, 1] + P[2, 1]) / 2, "a2 = L1 = 80.0", fontsize=8, color=C["azul"])
    ax.text((P[2, 0] + P[3, 0]) / 2 - 25, (P[2, 1] + P[3, 1]) / 2 + 8, "a3 = L2 = 80.0", fontsize=8, color=C["azul"])
    ax.text(P[3, 0] - 5, P[3, 1] - 32, "a4 = 55.2 (pinza, paralelogramo)", fontsize=8, color=C["naranja"])
    ax.set_aspect("equal")
    ax.set_xlabel("r: distancia horizontal al eje de la base (mm)")
    ax.set_ylabel("z (mm)")
    ax.set_title("Vista lateral (plano del brazo), postura inicial\nrojo = eje x_i, azul = eje z_i (solo {0}: vertical)")
    ax.set_xlim(-50, 200)
    ax.set_ylim(-10, 175)
    # 3D con triedros
    ax3 = fig.add_subplot(1, 2, 2, projection="3d")
    pts = [np.zeros(3)] + [T[:3, 3] for T in Ts]
    pts = np.array(pts) * 1000
    # dibujar con la forma real del codo (el marco 1 y el 2 comparten origen en el hombro)
    ax3.plot(pts[:, 0], pts[:, 1], pts[:, 2], "-o", color=C["azul"], lw=3)
    for i, T in enumerate([np.eye(4)] + Ts):
        o = T[:3, 3] * 1000
        for j, col in enumerate(["red", "green", "blue"]):
            v = T[:3, j] * 25
            ax3.quiver(o[0], o[1], o[2], v[0], v[1], v[2], color=col, lw=1.4)
        ax3.text(o[0], o[1], o[2] + 6, f"{{{i}}}", fontsize=9, weight="bold")
    ax3.set_xlabel("x (mm)")
    ax3.set_ylabel("y (mm)")
    ax3.set_zlabel("z (mm)")
    ax3.set_xlim(-20, 180)
    ax3.set_ylim(-100, 100)
    ax3.set_zlim(0, 180)
    ax3.view_init(22, -60)
    ax3.set_box_aspect((1, 1, 0.9), zoom=0.88)
    ax3.set_title("Sistemas de referencia DH (x rojo, y verde, z azul)")
    guardar("fig01_sistemas_referencia.png")


# ---------------------------------------------------------------- 2. configuraciones
def fig_configuraciones():
    confs = [("Inicial (Onshape)", M.HOME), ("Recoger en A", M.inversa((0.1444, 0.0370, 0.05))[0]),
             ("Sobre el embudo", M.inversa((0.0733, 0.1640, 0.135))[0]),
             ("Nido de la rampa", M.inversa((-0.01875, 0.10636, 0.0415))[0]),
             ("Casi extendido (q3=-12)", (0, rad(30), rad(-12))), ("Muy plegado (q3=-155)", (0, rad(120), rad(-155)))]
    fig, axs = plt.subplots(2, 3, figsize=(12, 6.5))
    for ax, (n, q) in zip(axs.flat, confs):
        dibujar_brazo(ax, q)
        p = M.tcp(q) * 1000
        ax.set_title(f"{n}\nq = ({deg(q[0]):.0f}, {deg(q[1]):.0f}, {deg(q[2]):.0f})  TCP = ({p[0]:.0f}, {p[1]:.0f}, {p[2]:.0f}) mm",
                     fontsize=9)
        ax.set_aspect("equal")
        ax.set_xlim(-60, 230)
        ax.set_ylim(-20, 190)
        ax.set_xlabel("r (mm)")
        ax.set_ylabel("z (mm)")
    plt.tight_layout()
    guardar("fig02_configuraciones.png")


# ---------------------------------------------------------------- 3. espacio de trabajo
def muestreo(n1=25, n2=120, n3=120):
    q2 = np.linspace(*M.LIM["q2"], n2)
    b = np.linspace(*M.LIM["beta"], n3)
    Q2, B = np.meshgrid(q2, b)
    Q3 = B - Q2
    ok = (Q3 >= M.LIM["q3"][0]) & (Q3 <= M.LIM["q3"][1])
    Q2, Q3 = Q2[ok], Q3[ok]
    r = M.L1 * np.cos(Q2) + M.L2 * np.cos(Q2 + Q3) + M.OFF_X
    z = M.D1 + M.L1 * np.sin(Q2) + M.L2 * np.sin(Q2 + Q3) + M.OFF_Z
    return Q2, Q3, r, z


def fig_espacio():
    Q2, Q3, r, z = muestreo()
    # seccion lateral: alcanzable con limites vs. sin limites (solo longitudes)
    th = np.linspace(0, 2 * np.pi, 400)
    fig, axs = plt.subplots(1, 2, figsize=(12, 5))
    ax = axs[0]
    cx, cz = M.OFF_X * 1000, (M.D1 + M.OFF_Z) * 1000
    ax.fill(cx + 160 * np.cos(th), cz + 160 * np.sin(th), color="#eeeeee", label="alcanzable solo por longitud (sin limites)")
    ax.scatter(r * 1000, z * 1000, s=2, color=C["azul"], label="alcanzable con limites articulares")
    ax.axhline(0, color="#8d6e63", lw=2)
    ax.text(150, -8, "mesa (z = 0)", color="#8d6e63", fontsize=8)
    for n, q in [("A/B", M.inversa((0.1444, 0.0370, 0.05))[0]), ("embudo", M.inversa((0.0733, 0.1640, 0.135))[0]),
                 ("nido", M.inversa((-0.01875, 0.10636, 0.0415))[0])]:
        p = M.tcp(q)
        ax.plot(math.hypot(p[0], p[1]) * 1000, p[2] * 1000, "*", ms=14, color=C["naranja"])
        ax.text(math.hypot(p[0], p[1]) * 1000 + 5, p[2] * 1000 + 4, n, fontsize=9)
    dibujar_brazo(ax, M.HOME, alfa=0.35)
    ax.set_aspect("equal")
    ax.set_xlabel("r (mm)")
    ax.set_ylabel("z (mm)")
    ax.set_title("Seccion del espacio de trabajo (plano del brazo)")
    ax.legend(loc="lower left", fontsize=8)
    ax.set_xlim(-120, 230)
    ax.set_ylim(-110, 240)
    # planta
    ax = axs[1]
    q1 = np.linspace(*M.LIM["q1"], 90)
    rr = np.linspace(r.min(), r.max(), 2)
    for a in q1:
        ax.plot([r.min() * 1000 * math.cos(a), r.max() * 1000 * math.cos(a)],
                [r.min() * 1000 * math.sin(a), r.max() * 1000 * math.sin(a)], color=C["azul"], lw=2.2, alpha=0.25)
    for rad_ in (r.min(), r.max()):
        ax.plot(rad_ * 1000 * np.cos(q1), rad_ * 1000 * np.sin(q1), color=C["azul"], lw=1.5)
    ax.plot(0, 0, "ks")
    ax.text(5, -15, "eje de la base", fontsize=8)
    ax.annotate("", (220 * math.cos(rad(110)), 220 * math.sin(rad(110))), (0, 0),
                arrowprops=dict(arrowstyle="-", ls="--", color="red"))
    ax.annotate("", (220 * math.cos(rad(-110)), 220 * math.sin(rad(-110))), (0, 0),
                arrowprops=dict(arrowstyle="-", ls="--", color="red"))
    ax.text(-200, 40, "zona NO alcanzable\n(giro de base > 110 grados)", color="red", fontsize=9)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"Vista en planta: anillo de r = {r.min() * 1000:.0f} a {r.max() * 1000:.0f} mm, q1 en [-110, 110] grados")
    guardar("fig03_espacio_trabajo.png")
    # 3D
    fig = plt.figure(figsize=(7, 5.5))
    ax = fig.add_subplot(projection="3d")
    idx = np.random.default_rng(0).choice(len(r), 2500, replace=False)
    for a in np.linspace(*M.LIM["q1"], 23):
        ax.scatter(r[idx][::4] * 1000 * math.cos(a), r[idx][::4] * 1000 * math.sin(a), z[idx][::4] * 1000, s=1,
                   c=z[idx][::4], cmap="viridis", alpha=0.6)
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_zlabel("z (mm)")
    ax.set_title("Espacio de trabajo 3D (nube de puntos alcanzables)")
    ax.view_init(25, -120)
    guardar("fig04_espacio_trabajo_3d.png")
    return r, z


# ---------------------------------------------------------------- 4. jacobiano y singularidades
def fig_jacobiano():
    Q2, Q3, r, z = muestreo(n2=160, n3=160)
    w = np.array([M.manipulabilidad((0, a, b)) for a, b in zip(Q2, Q3)])
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
    ax = axs[0]
    sc = ax.scatter(r * 1000, z * 1000, c=w * 1e6, s=4, cmap="inferno")
    plt.colorbar(sc, ax=ax, label="manipulabilidad w = |det J|  (cm^3/rad^3)")
    ax.set_aspect("equal")
    ax.set_xlabel("r (mm)")
    ax.set_ylabel("z (mm)")
    ax.set_title("Manipulabilidad en el espacio de trabajo\n(oscuro = cerca de una singularidad)")
    # aproximacion a la singularidad del codo extendido
    ax = axs[1]
    q3s = rad(np.linspace(-90, -0.5, 300))
    v = np.array([0.02, 0, 0])   # 20 mm/s hacia delante
    qd = []
    for q3 in q3s:
        q = (0, rad(30), q3)
        qd.append(np.abs(np.linalg.solve(M.jacobiano(q), v)))
    qd = deg(np.array(qd))
    ax.semilogy(deg(q3s), qd[:, 1], color=C["q2"], label="|dq2/dt| hombro")
    ax.semilogy(deg(q3s), qd[:, 2], color=C["q3"], label="|dq3/dt| codo")
    ax.axvspan(-10, 0, color="red", alpha=0.12)
    ax.text(-9.5, 600, "fuera de\nlimite\n(q3 > -10)", color="red", fontsize=8)
    ax.axhline(deg(4.0), color="k", ls="--", lw=1)
    ax.text(-88, deg(4.0) * 1.2, "velocidad maxima del servo (4 rad/s)", fontsize=8)
    ax.set_xlabel("q3 (grados): 0 = brazos alineados (codo extendido)")
    ax.set_ylabel("velocidad articular necesaria (grados/s)")
    ax.set_title("Singularidad de codo extendido: para mover el TCP a 20 mm/s\nhacia delante, las velocidades crecen sin limite")
    ax.legend()
    guardar("fig05_jacobiano_singularidad.png")


# ---------------------------------------------------------------- 5. trayectorias
PUNTOS = [("inicial (reposo)", (0.1200, -0.0019, 0.1000)), ("sobre A", (0.1444, 0.0370, 0.090)),
          ("agarre en A", (0.1444, 0.0370, 0.050)), ("sobre A", (0.1444, 0.0370, 0.095)),
          ("sobre B", (0.1047, -0.1074, 0.095)), ("entrega en B", (0.1047, -0.1074, 0.052)),
          ("sobre B", (0.1047, -0.1074, 0.090)), ("final (reposo)", (0.1200, -0.0019, 0.1000))]
TIEMPOS = [1.0, 0.8, 0.8, 1.6, 0.8, 0.8, 1.2]


def fig_perfiles():
    T = 2.0
    t = np.linspace(0, T, 400)
    fig, axs = plt.subplots(1, 3, figsize=(12, 3.6))
    for nombre, f, col in [("cubica", M.cubica, C["q1"]), ("quintica", M.quintica, C["q2"]),
                           ("trapezoidal", M.trapezoidal, C["q3"])]:
        s, sd, sdd = f(t, T)
        axs[0].plot(t, s, color=col, label=nombre)
        axs[1].plot(t, sd, color=col, label=nombre)
        axs[2].plot(t, sdd, color=col, label=nombre)
    for ax, n in zip(axs, ["s(t) posicion normalizada", "ds/dt (1/s)", "d2s/dt2 (1/s^2)"]):
        ax.set_title(n)
        ax.set_xlabel("t (s)")
    axs[0].legend()
    plt.tight_layout()
    guardar("fig06_perfiles_comparacion.png")


def trayectoria_tarea(perfil):
    return M.trayectoria_por_puntos([p for _, p in PUNTOS], TIEMPOS, perfil=perfil, dt=0.005)


def fig_trayectoria_articular():
    fig, axs = plt.subplots(3, 1, figsize=(11, 8.5), sharex=True)
    res = {}
    for perfil, ls in [("cubica", "--"), ("quintica", "-")]:
        t, Q, QD, QDD, qs = trayectoria_tarea(perfil)
        res[perfil] = (t, Q, QD, QDD)
        for j, k in enumerate(["q1", "q2", "q3"]):
            axs[0].plot(t, deg(Q[:, j]), ls, color=C[k], label=f"{k} {perfil}" if perfil == "quintica" or j == 0 else None)
            axs[1].plot(t, deg(QD[:, j]), ls, color=C[k])
            axs[2].plot(t, deg(QDD[:, j]), ls, color=C[k])
    tc = np.cumsum([0] + TIEMPOS)
    for ax in axs:
        for x in tc:
            ax.axvline(x, color="#999", lw=0.6)
    for x, (n, _) in zip(tc, PUNTOS):
        axs[0].text(x + 0.03, axs[0].get_ylim()[1] * 0.92, n, rotation=90, fontsize=7, va="top", color="#555")
    axs[0].set_ylabel("posicion (grados)")
    axs[1].set_ylabel("velocidad (grados/s)")
    axs[2].set_ylabel("aceleracion (grados/s^2)")
    axs[2].set_xlabel("t (s)")
    axs[0].legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.06))
    axs[0].set_title("Trayectoria articular de la tarea Pick & Place (linea continua = quintica, discontinua = cubica)")
    guardar("fig07_trayectoria_articular.png")
    # tabla resumen
    filas = []
    for perfil, (t, Q, QD, QDD) in res.items():
        filas.append((perfil, deg(np.abs(QD).max(0)), deg(np.abs(QDD).max(0)),
                      deg(np.abs(QDD[0])), t[-1]))
    return filas


def fig_trayectoria_cartesiana():
    t, Q, QD, QDD, qs = trayectoria_tarea("quintica")
    P = np.array([M.tcp(q) for q in Q]) * 1000
    fig = plt.figure(figsize=(12, 5))
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    ax.plot(P[:, 0], P[:, 1], P[:, 2], color=C["azul"], lw=2, label="TCP (trayectoria articular quintica)")
    W = np.array([p for _, p in PUNTOS]) * 1000
    ax.plot(W[:, 0], W[:, 1], W[:, 2], "--", color="#999", lw=1, label="lineas rectas entre puntos")
    ax.scatter(W[:, 0], W[:, 1], W[:, 2], color=C["naranja"], s=40, depthshade=False)
    for i, (n, p) in enumerate(PUNTOS[:-1]):
        if n not in ("sobre A", "sobre B") or i in (1, 4):
            ax.text(p[0] * 1000, p[1] * 1000, p[2] * 1000 + 6, n, fontsize=7)
    for xy, n in [((144.4, 37.0), "A"), ((104.7, -107.4), "B")]:
        ax.bar3d(xy[0] - 20, xy[1] - 20, 0, 40, 40, 44, color="#ddd", alpha=0.35)
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_zlabel("z (mm)")
    ax.legend(fontsize=8, loc="upper left")
    ax.view_init(28, -140)
    ax.set_title("Trayectoria del efector final")
    ax = fig.add_subplot(1, 2, 2)
    v = np.linalg.norm(np.gradient(P, t, axis=0), axis=1)
    ax.plot(t, v, color=C["azul"])
    for x in np.cumsum([0] + TIEMPOS):
        ax.axvline(x, color="#999", lw=0.6)
    ax.set_xlabel("t (s)")
    ax.set_ylabel("rapidez del TCP (mm/s)")
    ax.set_title("Rapidez del efector final (se detiene en cada punto)")
    guardar("fig08_trayectoria_cartesiana.png")


def fig_webots():
    ruta = os.path.join(DAT, "registro_demo.csv")
    if not os.path.exists(ruta):
        return None
    d = np.genfromtxt(ruta, delimiter=",", names=True)
    t = d["t"]
    fig, axs = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    for k, ref, med, col in [("q1", "q1_ref", "q1", C["q1"]), ("q2 (alfa)", "alfa_ref", "alfa", C["q2"]),
                             ("beta = q2+q3", "beta_ref", "beta", C["q3"])]:
        axs[0].plot(t, deg(d[ref]), color=col, lw=2.5, alpha=0.35)
        axs[0].plot(t, deg(d[med]), "--", color=col, lw=1, label=f"{k}: referencia (gruesa) / medida (fina)")
    axs[0].set_ylabel("angulo (grados)")
    axs[0].legend(fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.04))
    axs[0].set_title("Registro de Webots: demo completa (ciclo del cubo y ciclo de la pelota)")
    err = np.maximum.reduce([np.abs(deg(d["q1_ref"] - d["q1"])), np.abs(deg(d["alfa_ref"] - d["alfa"])),
                             np.abs(deg(d["beta_ref"] - d["beta"]))])
    axs[1].plot(t, err, color="#6a1b9a")
    axs[1].set_ylabel("error de seguimiento max (grados)")
    axs[1].set_xlabel("t (s)")
    guardar("fig09_webots_registro.png")
    fig = plt.figure(figsize=(7, 5.5))
    ax = fig.add_subplot(projection="3d")
    ax.plot(d["x"] * 1000, d["y"] * 1000, d["z"] * 1000, color=C["azul"], lw=1.4)
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_zlabel("z (mm)")
    ax.view_init(30, -135)
    ax.set_title("Trayectoria del TCP medida en Webots (demo completa)")
    guardar("fig10_webots_tcp_3d.png")
    return float(err.max()), float(np.percentile(err, 95)), float(t[-1] - t[0])


# ---------------------------------------------------------------- tablas
def tablas(filas_tray, webots):
    with open(os.path.join(DAT, "tabla_dh_home.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["i", "theta_i (grados)", "d_i (mm)", "a_i (mm)", "alpha_i (grados)"])
        for i, (th, d, a, al) in enumerate(M.tabla_dh(M.HOME), 1):
            w.writerow([i, f"{deg(th):.3f}", f"{d * 1000:.3f}", f"{a * 1000:.3f}", f"{deg(al):.1f}"])
    with open(os.path.join(DAT, "matrices_home.txt"), "w") as f:
        for i, T in enumerate(M.directa(M.HOME, todas=True), 1):
            f.write(f"T0{i}\n{np.array2string(T, precision=4, suppress_small=True)}\n")
        f.write(f"J(home)\n{np.array2string(M.jacobiano(M.HOME), precision=5, suppress_small=True)}\n")
        f.write(f"det J(home) = {M.det_jacobiano(M.HOME):.6e}\n")
    with open(os.path.join(DAT, "trayectorias_resumen.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["perfil", "vmax q1", "vmax q2", "vmax q3", "amax q1", "amax q2", "amax q3", "a(t=0) max", "duracion"])
        for perfil, vm, am, a0, T in filas_tray:
            w.writerow([perfil, *(f"{v:.1f}" for v in vm), *(f"{v:.1f}" for v in am), f"{a0.max():.1f}", f"{T:.2f}"])
    if webots:
        with open(os.path.join(DAT, "webots_seguimiento.txt"), "w") as f:
            f.write("error max (grados) = %.4f\nerror p95 (grados) = %.4f\nduracion (s) = %.1f\n" % webots)
    print("tablas listas")


if __name__ == "__main__":
    fig_marcos()
    fig_configuraciones()
    r, z = fig_espacio()
    print("alcance r: %.1f a %.1f mm, z: %.1f a %.1f mm" % (r.min() * 1000, r.max() * 1000, z.min() * 1000, z.max() * 1000))
    fig_jacobiano()
    fig_perfiles()
    filas = fig_trayectoria_articular()
    fig_trayectoria_cartesiana()
    wb = fig_webots()
    tablas(filas, wb)
    for p in filas:
        print(p[0], "vmax", np.round(p[1], 1), "amax", np.round(p[2], 1), "a0", np.round(p[3], 1))
    print("webots", wb)

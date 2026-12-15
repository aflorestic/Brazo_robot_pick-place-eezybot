"""Diagrama de la tarea (vista en planta de la celda de trabajo). Uso: python analisis/figura_tarea.py"""
import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mp  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(AQUI, "figuras")

# posiciones del mundo de Webots (mm)
A = (144.4, 37.0)
B = (104.7, -107.4)
NIDO = (-18.8, 106.4)
EMBUDO = (73.3, 164.0)
YAW_R = math.radians(10)
B_R = np.array([20.0, -100.0])


def rampa(p):
    R = np.array([[math.cos(YAW_R), -math.sin(YAW_R)], [math.sin(YAW_R), math.cos(YAW_R)]])
    return R @ (np.array(p) - B_R)


fig, axs = plt.subplots(1, 2, figsize=(13, 6), gridspec_kw={"width_ratios": [1.15, 1]})
ax = axs[0]
th = np.linspace(math.radians(-110), math.radians(110), 200)
ax.fill(np.r_[71 * np.cos(th), 197 * np.cos(th[::-1])], np.r_[71 * np.sin(th), 197 * np.sin(th[::-1])],
        color="#e3f2fd", label="espacio de trabajo (planta)")
ax.add_patch(mp.Circle((0, 0), 34, color="#1565c0", alpha=0.85))
ax.text(0, 0, "base\nq1", color="white", ha="center", va="center", fontsize=9, weight="bold")
for (x, y), n in [(A, "Pedestal A"), (B, "Pedestal B")]:
    ax.add_patch(mp.Rectangle((x - 20, y - 20), 40, 40, color="#bdbdbd"))
    ax.text(x, y - 30, n, ha="center", fontsize=9)
ax.add_patch(mp.Rectangle((A[0] - 6, A[1] - 6), 12, 12, color="#d32f2f"))
# contorno de la rampa (semicirculo + carril)
ang = np.linspace(0, math.pi, 100)
ext = np.array([rampa((70.2 + 58 * math.cos(a), 54.9 + 58 * math.sin(a))) for a in ang])
inn = np.array([rampa((70.2 + 42 * math.cos(a), 54.9 + 42 * math.sin(a))) for a in ang])
ax.fill(np.r_[ext[:, 0], inn[::-1, 0]], np.r_[ext[:, 1], inn[::-1, 1]], color="#1e88e5", alpha=0.6, label="rampa (pieza 017)")
carril = np.array([rampa(p) for p in [(14, 56), (26, 56), (26, 2), (14, 2)]])
ax.fill(carril[:, 0], carril[:, 1], color="#1e88e5", alpha=0.6)
ax.add_patch(mp.Circle(NIDO, 6, color="#fbc02d"))
ax.text(NIDO[0] - 12, NIDO[1] - 18, "nido\n(pelota)", fontsize=8, ha="right")
ax.add_patch(mp.Rectangle((EMBUDO[0] - 11, EMBUDO[1] - 12), 22, 24, fill=False, ec="#0d47a1", lw=2, angle=0))
ax.text(EMBUDO[0] + 16, EMBUDO[1], "embudo\n(z = 113 mm)", fontsize=8)
g = rampa((20, 40))
ax.plot([g[0] - 5, g[0] + 5], [g[1], g[1]], color="k", lw=4)
ax.text(g[0] + 8, g[1] - 4, "compuerta (servo SG90)", fontsize=8)
kw = dict(arrowstyle="-|>", lw=1.8, mutation_scale=14)
ax.annotate("", B, A, arrowprops=dict(color="#d32f2f", connectionstyle="arc3,rad=-0.35", **kw))
ax.text(175, -40, "Tarea 1:\ncubo A <-> B", color="#d32f2f", fontsize=9, weight="bold")
ax.annotate("", EMBUDO, NIDO, arrowprops=dict(color="#f9a825", connectionstyle="arc3,rad=-0.3", **kw))
ax.text(-120, 170, "Tarea 2: pelota\nnido -> embudo", color="#f57f17", fontsize=9, weight="bold")
ax.set_aspect("equal")
ax.set_xlim(-150, 230)
ax.set_ylim(-170, 240)
ax.set_xlabel("x (mm)")
ax.set_ylabel("y (mm)")
ax.set_title("Celda de trabajo (vista en planta, coordenadas del mundo)")
ax.legend(loc="lower left", fontsize=8)
ax.grid(alpha=0.3)

# diagrama de flujo de la tarea
ax = axs[1]
ax.axis("off")
pasos = ["Inicio: brazo en reposo", "Localizar el objeto\n(supervisor = 'camara')", "Cinematica inversa\n+ comprobar limites",
         "Aproximar por encima\n(trayectoria cubica)", "Bajar, cerrar pinza\ny levantar", "Llevar al destino\n(pedestal o embudo)",
         "Bajar y abrir pinza", "Rampa: compuerta abre\ny la pelota vuelve al nido", "Volver al reposo\ny repetir"]
for i, p in enumerate(pasos):
    y = 1 - i * 0.111
    col = "#fff3e0" if i == 7 else "#e3f2fd"
    ax.add_patch(mp.FancyBboxPatch((0.18, y - 0.068), 0.64, 0.07, boxstyle="round,pad=0.006", fc=col, ec="#1565c0"))
    ax.text(0.5, y - 0.033, p, ha="center", va="center", fontsize=9)
    if i < len(pasos) - 1:
        ax.annotate("", (0.5, y - 0.105), (0.5, y - 0.075), arrowprops=dict(arrowstyle="-|>", color="#1565c0"))
y_ini, y_fin = 1 - 0.033, 1 - 8 * 0.111 - 0.033
ax.plot([0.83, 0.92, 0.92], [y_fin, y_fin, y_ini], color="#888", lw=1.5)
ax.annotate("", (0.83, y_ini), (0.92, y_ini), arrowprops=dict(arrowstyle="-|>", color="#888", lw=1.5))
ax.text(0.935, 0.5, "repetir", rotation=90, va="center", fontsize=8, color="#666")
ax.set_xlim(0, 1)
ax.set_ylim(0.0, 1.0)
ax.set_title("Secuencia de la tarea (se alternan cubo y pelota)")
plt.tight_layout()
plt.savefig(os.path.join(FIG, "fig00_tarea.png"), dpi=150, bbox_inches="tight")
print("fig00_tarea.png")

"""Utilidades compartidas: carpetas de salida, CSV, estilo de gráficas y nombres."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RAIZ = Path(__file__).parent
RESULTADOS = RAIZ / "resultados"

NOMBRES = ["Base (q1)", "Brazo (q2 = alfa)", "Antebrazo (q3 = beta)", "Gripper (q4)"]
CORTOS = ["Base", "Brazo", "Antebrazo", "Gripper"]
# Mismos colores que la interfaz del banco: base azul, brazo naranja, antebrazo verde, gripper amarillo
COLORES = ["#2f6fdf", "#e8772e", "#2e9e5b", "#d4a514"]


def carpeta(nombre: str) -> Path:
    d = RESULTADOS / nombre
    d.mkdir(parents=True, exist_ok=True)
    return d


def guardar_csv(ruta: Path, encabezado: list[str], filas: list[list]) -> None:
    with ruta.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(encabezado)
        for fila in filas:
            w.writerow([_fmt(v) for v in fila])


def _fmt(v):
    if isinstance(v, float):
        return f"{v:.6g}"
    return v


def estilo():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 160, "font.size": 9, "axes.grid": True,
        "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False,
        "legend.frameon": False,
    })
    return plt

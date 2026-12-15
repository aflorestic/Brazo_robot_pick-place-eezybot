"""Actividad 7: calibración de los potenciómetros (Tabla 5) y del mapa servo -> articulación.

Guiado, con preguntas. Para cada sensor (A = brazo en A0, B = antebrazo en A1):
  1. Mueve el servo a una posición segura (te pide los grados de servo).
  2. Mides el ángulo real de la articulación con transportador y lo escribes.
  3. El script lee el ADC (promedio de 20 muestras).
Con dos puntos extremos (mín. y máx.) calcula la recta de la guía; con al menos tres intermedios
mide el error. Además ajusta grados de servo -> ángulo real (recta por mínimos cuadrados).

Uso:  .venv/bin/python -m dinamica calibrar [--puerto /dev/cu.usbmodemXXXX]
      .venv/bin/python -m dinamica calibrar --desde-csv mis_puntos.csv     (sin placa)
CSV de puntos: sensor,servo_grados,angulo_real_grados,adc
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from ..comun import carpeta, guardar_csv
from .comun_lab import ARCHIVO_CAL, ARTS, SENSORES, Placa, cargar_calibracion


def capturar_puntos(puerto) -> list[dict]:
    placa = Placa(puerto)
    pose = [90, 90, 150, 0]  # reposo del firmware; solo cambia la articulación que se calibra
    puntos = []
    try:
        for s, info in SENSORES.items():
            print(f"\nSensor {s} ({info['nombre']}, A{info['canal']}). Pon 2 extremos y al menos 3 intermedios.")
            while True:
                r = input(f"  grados de servo para {info['nombre']} (Enter = terminar este sensor): ").strip()
                if not r:
                    break
                anterior, pose[info["art"]] = pose[info["art"]], float(r)
                print(f"  Moviendo {info['nombre']} a {r} grados de servo...")
                try:
                    placa.orden("MOVE " + " ".join(f"{v:g}" for v in pose))
                except RuntimeError as e:  # fuera de un límite (p. ej. ERR LIMIT CODO): no se movió
                    pose[info["art"]] = anterior
                    print(f"  El Arduino no aceptó esa posición ({e}). Prueba con otra.")
                    continue
                ang = float(input("  ángulo medido con transportador (grados): "))
                a0, a1, d0, d1 = placa.leer_adc()
                adc, dev = (a0, d0) if info["canal"] == 0 else (a1, d1)
                print(f"  ADC = {adc:.1f} (desv. {dev:.1f})")
                puntos.append({"sensor": s, "servo_grados": float(r), "angulo_real_grados": ang, "adc": adc})
    finally:
        placa.cerrar()
    return puntos


def leer_csv(ruta: Path) -> list[dict]:
    with ruta.open(encoding="utf-8") as f:
        return [{k: (v if k == "sensor" else float(v)) for k, v in fila.items()} for fila in csv.DictReader(f)]


def calcular(puntos: list[dict]) -> dict:
    resultado = {"servo_a_articulacion": {}, "potenciometros": {}}
    filas = []
    for s, info in SENSORES.items():
        pts = [p for p in puntos if p["sensor"] == s]
        if len(pts) < 2:
            raise SystemExit(f"El sensor {s} necesita al menos 2 puntos (tiene {len(pts)}).")
        lo = min(pts, key=lambda p: p["angulo_real_grados"])
        hi = max(pts, key=lambda p: p["angulo_real_grados"])
        c = {"q_min": lo["angulo_real_grados"], "q_max": hi["angulo_real_grados"],
             "adc_min": lo["adc"], "adc_max": hi["adc"]}
        resultado["potenciometros"][s] = c
        for p in sorted(pts, key=lambda p: p["angulo_real_grados"]):
            est = c["q_min"] + (p["adc"] - c["adc_min"]) / (c["adc_max"] - c["adc_min"]) * (c["q_max"] - c["q_min"])
            filas.append([s, info["nombre"], p["angulo_real_grados"], p["adc"], est, est - p["angulo_real_grados"],
                          "extremo" if p in (lo, hi) else "intermedio"])
        # servo -> articulación: q = signo (servo - servo_en_cero), ajustada por mínimos cuadrados
        x = np.array([p["servo_grados"] for p in pts])
        y = np.array([p["angulo_real_grados"] for p in pts])
        pend, inter = np.polyfit(x, y, 1)
        resultado["servo_a_articulacion"][info["nombre"]] = {
            "signo": float(np.sign(pend)), "servo_en_cero": float(-inter / pend), "pendiente_medida": float(pend)}
        print(f"Servo {info['nombre']}: q = {pend:.3f} * servo {inter:+.2f}  (pendiente ideal ±1)")
    d = carpeta("sesion3")
    guardar_csv(d / "tabla5_calibracion.csv",
                ["sensor", "articulacion", "angulo_conocido_grados", "adc", "angulo_estimado_grados", "error_grados", "tipo"],
                filas)
    inter = [abs(f[5]) for f in filas if f[6] == "intermedio"]
    if len(inter) < 3 * len(SENSORES):
        print("Aviso: la guía pide al menos 3 posiciones intermedias por sensor.")
    if inter:
        print(f"Error en intermedios: máx {max(inter):.2f}°, medio {np.mean(inter):.2f}° (no linealidad + lectura)")
    ARCHIVO_CAL.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Guardado {ARCHIVO_CAL} y {d / 'tabla5_calibracion.csv'}")
    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto")
    ap.add_argument("--desde-csv", type=Path)
    a = ap.parse_args()
    puntos = leer_csv(a.desde_csv) if a.desde_csv else capturar_puntos(a.puerto)
    if not a.desde_csv:
        with (carpeta("sesion3") / "puntos_calibracion.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["sensor", "servo_grados", "angulo_real_grados", "adc"])
            w.writeheader()
            w.writerows(puntos)
    calcular(puntos)


if __name__ == "__main__":
    main()

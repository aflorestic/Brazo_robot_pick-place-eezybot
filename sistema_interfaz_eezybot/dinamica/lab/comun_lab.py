"""Conexión con firmware/lab_dinamica y conversiones servo <-> articulación <-> potenciómetro."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from ..piezas import cargar_parametros

CARPETA = Path(__file__).parent
ARCHIVO_CAL = CARPETA / "calibracion_lab.json"
ARTS = ["BASE", "BRAZO", "ANTEBRAZO", "GRIPPER"]
# Articulaciones con potenciómetro (canal = columna de la línea D y de CAL): 0 -> brazo (q2), 1 -> antebrazo (q3).
# En la placa: ESP8266 con ADS1115, entradas A1 y A2 del ADS (en mV); Arduino UNO, A0 y A1 (en cuentas).
SENSORES = {"A": {"canal": 0, "art": 1, "nombre": "BRAZO"}, "B": {"canal": 1, "art": 2, "nombre": "ANTEBRAZO"}}


def cargar_calibracion() -> dict:
    """Mapa servo -> articulación y calibración de potenciómetros. Si aún no se calibró, usa los
    supuestos de parametros.json y avisa."""
    p = cargar_parametros()
    cal = {"servo_a_articulacion": p["servo_a_articulacion"], "potenciometros": {}, "calibrado": False}
    if ARCHIVO_CAL.exists():
        guardado = json.loads(ARCHIVO_CAL.read_text(encoding="utf-8"))
        cal["servo_a_articulacion"].update(guardado.get("servo_a_articulacion", {}))
        cal["potenciometros"] = guardado.get("potenciometros", {})
        cal["calibrado"] = True
    return cal


def servo_a_q(grados_servo, art: str, cal: dict):
    m = cal["servo_a_articulacion"][art]
    k = m.get("pendiente_medida", m["signo"])  # pendiente medida en la calibración (ideal ±1)
    return k * (np.asarray(grados_servo, float) - m["servo_en_cero"])


def q_a_servo(q_grados, art: str, cal: dict):
    m = cal["servo_a_articulacion"][art]
    k = m.get("pendiente_medida", m["signo"])
    return np.asarray(q_grados, float) / k + m["servo_en_cero"]


def adc_a_q(adc, sensor: str, cal: dict):
    """Ecuación de calibración de la guía: q = qmin + (ADC - ADCmin)/(ADCmax - ADCmin) (qmax - qmin)."""
    c = cal["potenciometros"][sensor]
    return c["q_min"] + (np.asarray(adc, float) - c["adc_min"]) / (c["adc_max"] - c["adc_min"]) * (c["q_max"] - c["q_min"])


class Placa:
    """Puerto serie hacia firmware/lab_dinamica (espera el READY del reinicio; el ESP8266 a veces no se reinicia
    al abrir el puerto, y entonces sigue tras 4 s con PING)."""

    def __init__(self, puerto: str | None):
        import serial

        if puerto is None:
            from eezybot.conexion import detectar_arduino
            puerto = detectar_arduino()
            if puerto is None:
                raise SystemExit("No encuentro el Arduino. Indica el puerto con --puerto.")
        self.serie = serial.Serial(puerto, 115200, timeout=0.2)
        fin = time.time() + 4
        while time.time() < fin:
            l = self.leer()
            if l and l.startswith("READY"):
                break
        self.orden("PING", espera="PONG")

    def enviar(self, texto: str):
        self.serie.write((texto + "\n").encode())

    def leer(self) -> str | None:
        b = self.serie.readline()
        return b.decode(errors="replace").strip() if b else None

    def orden(self, texto: str, espera: str = "OK", timeout: float = 30.0) -> str:
        self.enviar(texto)
        fin = time.time() + timeout
        while time.time() < fin:
            l = self.leer()
            if l is None:
                continue
            if l.startswith(espera):
                return l
            if l.startswith("ERR") or l == "STOP":
                raise RuntimeError(f"{texto} -> {l}")
        raise TimeoutError(f"sin respuesta a {texto}")

    def leer_adc(self, muestras: int = 20) -> tuple[float, float, float, float]:
        """Promedio y desviación de A0 y A1 con el brazo quieto."""
        self.enviar("CAL")
        vals = []
        fin = time.time() + 10
        while len(vals) < muestras:
            if time.time() > fin:
                self.enviar("x")
                raise TimeoutError("el Arduino no envía lecturas ADC (¿firmware lab_dinamica cargado?)")
            l = self.leer()
            if l and l.startswith("ADC "):
                a, b = l.split()[1:3]
                vals.append((int(a), int(b)))
        self.enviar("x")
        self._esperar_ok()
        v = np.array(vals, float)
        return v[:, 0].mean(), v[:, 1].mean(), v[:, 0].std(), v[:, 1].std()

    def _esperar_ok(self):
        fin = time.time() + 3
        while time.time() < fin:
            if self.leer() == "OK":
                return

    def cerrar(self):
        try:
            self.enviar("STOP")
        finally:
            self.serie.close()

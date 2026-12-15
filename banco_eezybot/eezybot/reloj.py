"""Reloj que usan el driver y las pruebas.

El simulador puede acelerar el tiempo (escala > 1) para que las pruebas
largas terminen en segundos. Con el robot real la escala siempre es 1.
"""
from __future__ import annotations

import time


class Reloj:
    def __init__(self, escala: float = 1.0):
        if escala <= 0:
            raise ValueError("La escala del reloj debe ser positiva")
        self.escala = escala
        self._inicio = time.monotonic()

    def ahora(self) -> float:
        """Segundos transcurridos (en tiempo del robot)."""
        return (time.monotonic() - self._inicio) * self.escala

    def dormir(self, segundos: float) -> None:
        if segundos > 0:
            time.sleep(segundos / self.escala)

    def real(self, segundos: float) -> float:
        """Convierte segundos del robot a segundos reales."""
        return segundos / self.escala

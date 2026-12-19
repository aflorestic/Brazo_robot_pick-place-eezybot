"""Guarda cada corrida del banco en reportes/<fecha_hora>/."""
from __future__ import annotations

import csv
import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from ..config import RAIZ
from .base import Resultado, Veredicto

CARPETA_REPORTES = RAIZ / "reportes"


class Sesion:
    """Una corrida del banco: abre el log del protocolo y al final escribe los reportes."""

    def __init__(self, carpeta_base: Path | None = None):
        self.inicio = datetime.now()
        base = Path(carpeta_base) if carpeta_base is not None else CARPETA_REPORTES
        self.carpeta = base / self.inicio.strftime("%Y-%m-%d_%H%M%S")
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self._log = (self.carpeta / "protocolo.log").open("w", encoding="utf-8")

    def registrar(self, t: float, direccion: str, linea: str) -> None:
        """Se pasa a Brazo(registro=...) para guardar cada línea enviada y recibida."""
        self._log.write(f"{t:10.3f} {direccion} {linea}\n")

    def cerrar(self) -> None:
        if not self._log.closed:
            self._log.close()

    def descartar(self) -> None:
        """Borra la carpeta si la corrida no llegó a empezar (p. ej. no había robot)."""
        self.cerrar()
        for archivo in self.carpeta.iterdir():
            archivo.unlink()
        self.carpeta.rmdir()

    def guardar(self, resultados: list[Resultado], datos: dict) -> Path:
        self.cerrar()
        filas = [asdict(r) | {"veredicto": r.veredicto.value} for r in resultados]
        resumen = {v.value: sum(r.veredicto is v for r in resultados) for v in Veredicto}
        aprobado = resumen["FAIL"] == 0 and resumen["ERROR"] == 0

        (self.carpeta / "resultados.json").write_text(
            json.dumps(
                {"fecha": self.inicio.isoformat(timespec="seconds"), **datos, "resumen": resumen,
                 "aprobado": aprobado, "resultados": filas},
                ensure_ascii=False, indent=2,
            ),
            encoding="utf-8",
        )

        with (self.carpeta / "resultados.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["prueba", "nombre", "veredicto", "duracion_s", "confirmado", "detalle", "mediciones"])
            for r in resultados:
                w.writerow([r.id, r.nombre, r.veredicto.value, r.duracion_s, _confirmado(r.confirmado),
                            r.detalle, json.dumps(r.mediciones, ensure_ascii=False)])

        (self.carpeta / "reporte.md").write_text(self._markdown(resultados, datos, resumen, aprobado), encoding="utf-8")
        return self.carpeta

    def _markdown(self, resultados, datos, resumen, aprobado) -> str:
        lineas = [
            "# Reporte de pruebas · EEZYbotARM MK1",
            "",
            f"- **Fecha:** {self.inicio:%Y-%m-%d %H:%M:%S}",
        ]
        lineas += [f"- **{k.capitalize()}:** {v}" for k, v in datos.items()]
        lineas += [
            f"- **Resultado global:** {'APROBADO' if aprobado else 'NO APROBADO'} "
            f"({resumen['PASS']} PASS · {resumen['FAIL']} FAIL · {resumen['ERROR']} ERROR · {resumen['OMITIDA']} omitidas)",
            "",
            "| Prueba | Veredicto | Duración | Confirmación visual | Detalle |",
            "|---|---|---|---|---|",
        ]
        for r in resultados:
            lineas.append(f"| {r.nombre} | {r.veredicto.value} | {r.duracion_s:.1f} s | {_confirmado(r.confirmado)} | {r.detalle} |")
        lineas += ["", "## Mediciones", ""]
        for r in resultados:
            if r.mediciones:
                valores = ", ".join(f"{k} = {v}" for k, v in r.mediciones.items())
                lineas.append(f"- **{r.nombre}:** {valores}")
        lineas += ["", "El tráfico completo con el Arduino está en `protocolo.log`.", ""]
        return "\n".join(lineas)


def _confirmado(valor: bool | None) -> str:
    return {True: "sí", False: "no", None: "—"}[valor]

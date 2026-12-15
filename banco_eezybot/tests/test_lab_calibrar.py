"""Calibración guiada del laboratorio (dinamica/lab/calibrar.py) con un Arduino de mentira."""
import pytest

pytest.importorskip("numpy")
from dinamica.lab import calibrar  # noqa: E402


class PlacaFalsa:
    """Responde como firmware/lab_dinamica: rechaza lo que sale del codo (antebrazo + brazo entre 210 y 327)."""

    ordenes: list[str] = []

    def __init__(self, puerto):
        PlacaFalsa.ordenes = []

    def orden(self, texto):
        PlacaFalsa.ordenes.append(texto)
        b, a = (float(v) for v in texto.split()[2:4])
        if not 210 <= a + b <= 327:
            raise RuntimeError(f"{texto} -> ERR LIMIT CODO 210 327")
        return "OK"

    def leer_adc(self):
        return 400.0, 500.0, 0.5, 0.5

    def cerrar(self):
        pass


def test_una_posicion_rechazada_no_corta_la_calibracion(monkeypatch, capsys):
    monkeypatch.setattr(calibrar, "Placa", PlacaFalsa)
    respuestas = iter([
        "50",             # brazo 50 con el antebrazo en 150: el codo queda en 200, el Arduino no lo acepta
        "100", "10", "",  # brazo 100: se mueve, se mide 10° y se termina el sensor A
        "150", "-5", "",  # antebrazo 150: con el brazo en 100 (no en 145)
    ])
    monkeypatch.setattr("builtins.input", lambda *_: next(respuestas))
    puntos = calibrar.capturar_puntos(None)
    assert [(p["sensor"], p["servo_grados"]) for p in puntos] == [("A", 100.0), ("B", 150.0)]
    assert PlacaFalsa.ordenes == ["MOVE 90 50 150 0", "MOVE 90 100 150 0", "MOVE 90 100 150 0"]
    assert "no aceptó esa posición" in capsys.readouterr().out

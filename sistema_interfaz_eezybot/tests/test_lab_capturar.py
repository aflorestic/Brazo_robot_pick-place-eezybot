"""`python -m dinamica capturar` contra el firmware del laboratorio compilado en la PC (UNO y ESP8266).

La placa es el .ino real (herramientas/lab_en_pc) conectado al antebrazo simulado de test_pid.py, que cede por el
peso; el sensor del antebrazo da 303 en 80° de servo y 703 en 180° (cuentas en el UNO, mV en el ESP8266)."""
import csv
import sys
from collections import deque

import pytest

pytest.importorskip("numpy")
pytest.importorskip("matplotlib")
from dinamica.lab import capturar  # noqa: E402
from dinamica.piezas import cargar_parametros  # noqa: E402
from herramientas.lab_en_pc.lab_en_pc import compilador, compilar  # noqa: E402
from tests.test_pid import Compilado, Robot, adc  # noqa: E402


@pytest.fixture(scope="module", params=["uno", "esp8266"])
def lib(request, tmp_path_factory):
    if not compilador():
        pytest.skip("hace falta clang++ o g++ para compilar el firmware en la PC")
    return Compilado(compilar(tmp_path_factory.mktemp(f"cap_{request.param}"), placa=request.param), request.param)


class PlacaPC:
    """Lo mismo que comun_lab.Placa, pero hablando con el firmware compilado en vez del puerto serie."""

    def __init__(self, robot):
        self.robot, self.pendientes, self.enviados = robot, deque(), []

    def enviar(self, texto):
        self.enviados.append(texto)
        self.pendientes.extend(self.robot.orden(texto))

    def leer(self):
        assert self.pendientes, "capturar esperaba otra línea y la placa ya no tenía nada que decir"
        return self.pendientes.popleft()

    def orden(self, texto, espera="OK"):
        self.enviar(texto)
        while self.pendientes:
            l = self.pendientes.popleft()
            if l.startswith(espera):
                return l
            if l.startswith("ERR") or l == "STOP":
                raise RuntimeError(f"{texto} -> {l}")
        raise TimeoutError(f"sin respuesta a {texto}")

    def cerrar(self):
        self.enviar("STOP")


@pytest.fixture
def banco(lib, monkeypatch, tmp_path):
    """Prepara capturar con una calibración conocida; devuelve (robot, placa, carpeta de resultados)."""
    cal = {"servo_a_articulacion": cargar_parametros()["servo_a_articulacion"], "calibrado": True,
           "potenciometros": {"A": {"q_min": 0, "q_max": 100, "adc_min": 300, "adc_max": 700},
                              # antebrazo: servo_en_cero 155, así que 80° de servo es q = -75 y 180° es q = 25
                              "B": {"q_min": -75, "q_max": 25, "adc_min": 303, "adc_max": 703}}}
    robot = Robot(lib)
    placa = PlacaPC(robot)
    monkeypatch.setattr(capturar, "cargar_calibracion", lambda: cal)
    monkeypatch.setattr(capturar, "Placa", lambda puerto: placa)
    monkeypatch.setattr(capturar, "carpeta", lambda nombre: tmp_path)
    return robot, placa, tmp_path


def correr(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["capturar", "--duracion", "3", "--si", *args])
    capturar.main()


def leer_csv(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.reader(f))


def test_con_pid_lo_enciende_antes_del_ensayo(banco, monkeypatch, capsys):
    robot, placa, d = banco
    correr(monkeypatch, "--pid", "1", "1", "0")
    assert placa.enviados[0] == "PID 1 1 0 303 80 703 180"
    assert placa.enviados[1].startswith("TRAY 3000 ")
    crudo = leer_csv(d / "T3s_carga0g_ensayo1_pid1-1-0_crudo.csv")
    assert crudo[0][-1] == "orden_antebrazo" and all(len(f) == 8 for f in crudo)
    assert float(crudo[-1][7]) > 166                      # la orden compensa lo que cede...
    assert robot.planta.real == pytest.approx(165, abs=0.5)   # ...y el antebrazo llega
    assert (d / "T3s_carga0g_ensayo1_pid1-1-0.csv").exists()
    assert "Kp 1, Ki 1, Kd 0" in capsys.readouterr().out


def test_sin_pid_lo_apaga_por_si_quedo_encendido(banco, monkeypatch):
    robot, placa, d = banco
    assert robot.orden("PID 1 1 0 303 80 703 180") == ["OK"]     # encendido de una sesión anterior
    correr(monkeypatch)
    assert placa.enviados[0] == "PID OFF"
    crudo = leer_csv(d / "T3s_carga0g_ensayo1_crudo.csv")
    assert all(len(f) == 7 for f in crudo)
    assert 165 - robot.planta.real > 2                   # sin PID se queda corto por el peso


def test_si_el_sensor_no_coincide_no_se_mueve(banco, monkeypatch):
    robot, placa, _ = banco
    robot.fallo = lambda t: adc(100)                     # el servo está en 150 y el sensor dice 100
    with pytest.raises(SystemExit, match="No se encendió el PID .ERR SENSOR"):
        correr(monkeypatch, "--pid", "1", "0", "0")
    assert not any(e.startswith("TRAY") for e in placa.enviados)


@pytest.mark.parametrize("ganancias, motivo", [
    (("4", "1", "0"), "oscila"), (("1", "1", "0,5"), "invalid float"), (("1", "1", "0.5"), "Kd de 0 a 0.1"),
])
def test_ganancias_peligrosas_no_llegan_a_la_placa(banco, monkeypatch, capsys, ganancias, motivo):
    _, placa, _ = banco
    with pytest.raises(SystemExit) as e:
        correr(monkeypatch, "--pid", *ganancias)
    assert motivo in str(e.value) + capsys.readouterr().err
    assert placa.enviados == []


def test_sin_calibrar_el_antebrazo_no_se_puede_usar_el_pid(banco, monkeypatch):
    _, placa, _ = banco
    cal = capturar.cargar_calibracion()
    del cal["potenciometros"]["B"]
    with pytest.raises(SystemExit, match="falta calibrar el sensor del antebrazo"):
        correr(monkeypatch, "--pid", "1", "1", "0")
    assert placa.enviados == []

"""Lectura de los potenciómetros con el ADS1115 (orden SENSORS): simulador, protocolo y driver."""
import pytest

from eezybot.protocolo import ErrorRobot, parsear_sensores
from eezybot.simulador import SENSOR_MV0, SENSOR_MV_GRADO, SERVO_SESGO, FirmwareSimulado


def mv(i: int, orden: float) -> int:
    """Lo que mide el sensor de la articulación i con el servo simulado quieto en esa orden (se queda corto)."""
    return int(SENSOR_MV0[i] + SENSOR_MV_GRADO[i] * (orden + SERVO_SESGO[i]) + 0.5)


def test_simulador_mide_la_posicion_real():
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    assert fw.procesar("SENSORS", 0.0)[-1] == f"SENS {mv(0, 90)} {mv(1, 90)} {mv(2, 150)}"
    fw.procesar("MOVE BASE 120 1000", 0.0)
    a_medias = int(fw.procesar("SENSORS", 500.0)[-1].split()[1])
    assert mv(0, 90) < a_medias < mv(0, 120)          # sigue al servo, no al objetivo
    assert fw.procesar("SENSORS", 2000.0)[-1].split()[1] == str(mv(0, 120))


def test_simulador_mide_tras_stop_y_sin_ads_avisa():
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    fw.procesar("STOP", 0.0)
    assert fw.procesar("SENSORS", 10.0)[-1].startswith("SENS ")   # con los servos sueltos se mueve a mano
    assert FirmwareSimulado(sensores=False).procesar("SENSORS", 0.0)[-1] == "ERR NOSENSOR"


def test_parsear_sensores():
    assert parsear_sensores("SENS 1027 1662 -1") == {"BASE": 1027, "BRAZO": 1662, "ANTEBRAZO": None}
    for malo in ("SENS 1 2", "POS 1 2 3", "SENS 1 x 3"):
        with pytest.raises(ErrorRobot):
            parsear_sensores(malo)


def test_driver_sensores(brazo):
    assert brazo.sensores() == {"BASE": mv(0, 90), "BRAZO": mv(1, 90), "ANTEBRAZO": mv(2, 150)}
    brazo.conexion.firmware.sensores = False
    assert brazo.sensores() is None


def test_driver_firmware_viejo(brazo, monkeypatch):
    monkeypatch.delattr(FirmwareSimulado, "_cmd_sensors")   # como un firmware de antes del 9 dic 2026: ERR CMD
    with pytest.raises(ErrorRobot, match="Sube otra vez"):
        brazo.sensores()

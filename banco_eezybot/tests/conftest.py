from pathlib import Path

import pytest

from eezybot import Brazo, ConexionSimulada, cargar_config
from eezybot import config as modulo_config

ESCALA = 100  # el tiempo del simulador corre 100 veces más rápido
# Los tests usan su propia calibración, fija: config/calibracion.json es la del brazo y cambia al calibrarlo.
CALIBRACION_PRUEBAS = Path(__file__).with_name("calibracion_pruebas.json")


@pytest.fixture(autouse=True)
def calibracion_fija(monkeypatch):
    """La CLI y lo que no recibe una ruta usan también la calibración de pruebas, nunca la del brazo."""
    monkeypatch.setattr(modulo_config, "CONFIG_POR_DEFECTO", CALIBRACION_PRUEBAS)


@pytest.fixture
def config():
    return cargar_config(CALIBRACION_PRUEBAS)


@pytest.fixture
def brazo(config):
    b = Brazo(ConexionSimulada(escala=ESCALA), config)
    b.conectar()
    b.habilitar()  # el firmware 0.3 arranca con los servos sueltos
    yield b
    b.cerrar()

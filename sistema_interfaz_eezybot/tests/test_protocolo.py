import pytest

from eezybot.protocolo import (
    ErrorComando,
    ErrorRobot,
    normalizar_articulacion,
    parsear_estado,
    parsear_info,
    parsear_limites,
)


def test_parsear_estado():
    e = parsear_estado("POS 90 75 150 0 MOV 1 STOP 0")
    assert e.posiciones == {"BASE": 90, "BRAZO": 75, "ANTEBRAZO": 150, "GRIPPER": 0}
    assert e.moviendo and not e.detenido
    assert e.lista() == [90, 75, 150, 0]


@pytest.mark.parametrize("linea", ["POS 1 2 3 MOV 0 STOP 0", "OK", "POS 1 2 3 4 MOV 0 X 0"])
def test_estado_invalido(linea):
    with pytest.raises(ErrorRobot):
        parsear_estado(linea)


def test_info_y_limites():
    assert parsear_info("OK EEZYBOT-FW 0.2 J=4") == {"firmware": "EEZYBOT-FW", "version": "0.2", "articulaciones": "4"}
    assert parsear_limites("LIM BRAZO 30 150 90") == (30, 150, 90)


def test_error_comando():
    e = ErrorComando("ERR LIMIT BRAZO 30 150")
    assert e.codigo == "LIMIT"
    assert e.parametros == ["BRAZO", "30", "150"]


def test_articulaciones():
    assert normalizar_articulacion(" brazo ") == "BRAZO"
    with pytest.raises(ValueError):
        normalizar_articulacion("codo")

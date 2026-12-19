from eezybot import Brazo, ConexionSimulada
from eezybot.banco import POR_ID, PRUEBAS, Contexto, Operador, OperadorAutomatico, Sesion, Veredicto, ejecutar
from tests.conftest import ESCALA

OPCIONES_RAPIDAS = {"resistencia_minutos": 0.5, "gripper_ciclos": 3}


class OperadorDeMentira(Operador):
    """Responde siempre lo mismo, para simular a la persona."""
    interactivo = True

    def __init__(self, respuesta=True, desvio_mm=1.0):
        self.respuesta = respuesta
        self.desvio_mm = desvio_mm
        self.preguntas = []

    def confirmar(self, pregunta):
        self.preguntas.append(pregunta)
        return self.respuesta

    def pedir_numero(self, pregunta):
        return self.desvio_mm


def correr(config, operador, ids=None, conexion=None):
    brazo = Brazo(conexion or ConexionSimulada(escala=ESCALA), config)
    brazo.conectar()
    pruebas = [POR_ID[i] for i in ids] if ids else PRUEBAS
    try:
        return {r.id: r for r in ejecutar(pruebas, Contexto(brazo, config, operador, dict(OPCIONES_RAPIDAS)))}
    finally:
        brazo.cerrar()


def test_todo_aprueba_en_modo_automatico(config):
    resultados = correr(config, OperadorAutomatico())
    assert resultados["repetibilidad"].veredicto is Veredicto.OMITIDA
    for id_, r in resultados.items():
        if id_ != "repetibilidad":
            assert r.veredicto is Veredicto.PASS, f"{id_}: {r.detalle}"
    assert "sin confirmación visual" in resultados["recorrido"].detalle
    assert resultados["recorrido"].confirmado is None


def test_con_operador_que_confirma(config):
    operador = OperadorDeMentira(respuesta=True, desvio_mm=1.5)
    resultados = correr(config, operador, ["recorrido", "repetibilidad"])
    assert resultados["recorrido"].veredicto is Veredicto.PASS
    assert resultados["recorrido"].confirmado is True
    assert len(operador.preguntas) == 4  # una por articulación
    assert resultados["repetibilidad"].mediciones["desvio_mm"] == 1.5


def test_operador_dice_que_no(config):
    r = correr(config, OperadorDeMentira(respuesta=False), ["gripper"])["gripper"]
    assert r.veredicto is Veredicto.FAIL
    assert r.confirmado is False


def test_repetibilidad_fuera_de_tolerancia(config):
    r = correr(config, OperadorDeMentira(desvio_mm=9), ["repetibilidad"])["repetibilidad"]
    assert r.veredicto is Veredicto.FAIL


def test_resistencia_detecta_reinicio(config):
    conexion = ConexionSimulada(escala=ESCALA, reinicio_cada=60)
    r = correr(config, OperadorAutomatico(), ["resistencia"], conexion)["resistencia"]
    assert r.veredicto is Veredicto.FAIL
    assert "reinició" in r.detalle
    assert r.mediciones["reinicios_arduino"] == 1


def test_firmware_con_limites_distintos_falla(config):
    brazo = Brazo(ConexionSimulada(escala=ESCALA), config)
    brazo.conectar()
    brazo.comando("LIMITS BRAZO 0 180 90")  # alguien cambió el firmware a mano
    r = ejecutar([POR_ID["limites"]], Contexto(brazo, config, OperadorAutomatico()))[0]
    assert r.veredicto is Veredicto.FAIL
    assert "BRAZO" in r.detalle


def test_reporte(config, tmp_path):
    sesion = Sesion(tmp_path)
    brazo = Brazo(ConexionSimulada(escala=ESCALA), config, sesion.registrar)
    brazo.conectar()
    resultados = ejecutar([POR_ID["conexion"], POR_ID["limites"]], Contexto(brazo, config, OperadorAutomatico()))
    carpeta = sesion.guardar(resultados, {"conexion": "simulador"})
    for archivo in ("reporte.md", "resultados.csv", "resultados.json", "protocolo.log"):
        assert (carpeta / archivo).stat().st_size > 0
    assert "APROBADO" in (carpeta / "reporte.md").read_text(encoding="utf-8")
    assert "> PING" in (carpeta / "protocolo.log").read_text(encoding="utf-8")

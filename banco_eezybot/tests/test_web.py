"""La interfaz web contra el simulador: servidor real en un puerto libre."""
import json
import threading
import time
import urllib.request

import pytest

from eezybot.banco import reporte
from eezybot.web import Servicio, crear_servidor

from .conftest import CALIBRACION_PRUEBAS


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setattr(reporte, "CARPETA_REPORTES", tmp_path / "reportes")
    config = tmp_path / "calibracion.json"
    config.write_text(CALIBRACION_PRUEBAS.read_text(encoding="utf-8"), encoding="utf-8")
    servicio = Servicio(config)
    servidor = crear_servidor(servicio, "127.0.0.1", 0)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{servidor.server_address[1]}"

    def llamar(ruta, cuerpo=None):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        pedido = urllib.request.Request(base + ruta, data=datos, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(pedido, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    llamar.base = base
    yield llamar, servicio
    servicio.cerrar()
    servidor.shutdown()


def esperar(condicion, segundos=20):
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        if condicion():
            return True
        time.sleep(0.05)
    return False


def test_pagina_y_sin_conexion(web):
    llamar, _ = web
    with urllib.request.urlopen(llamar.base + "/", timeout=5) as r:
        assert "Banco EEZYbot" in r.read().decode("utf-8")
    estado, r = llamar("/api/resumen")
    assert estado == 200 and r["conectado"] is False
    estado, r = llamar("/api/mover", {"pose": {"BASE": 100}})
    assert estado == 400 and "conecta" in r["error"]


def test_mover_y_limites(web):
    llamar, servicio = web
    assert llamar("/api/conectar", {"modo": "sim"})[0] == 200
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    assert llamar("/api/mover", {"pose": {"BASE": 120}, "ms": 0})[0] == 200
    assert esperar(lambda: servicio.estado and servicio.estado["posiciones"]["BASE"] == 120)
    estado, r = llamar("/api/mover", {"pose": {"BRAZO": 170}})
    assert estado == 502 and "LIMIT" in r["error"]


def test_parar_y_habilitar(web):
    llamar, servicio = web
    llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    llamar("/api/parar", {})
    assert esperar(lambda: servicio.estado["detenido"])
    assert llamar("/api/mover", {"pose": {"BASE": 100}})[0] == 400
    llamar("/api/habilitar", {})
    assert esperar(lambda: not servicio.estado["detenido"])


def test_corrida_con_preguntas(web):
    llamar, servicio = web
    llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    estado, _ = llamar("/api/pruebas/ejecutar", {"ids": ["conexion", "gripper"], "automatico": False,
                                                  "opciones": {"gripper_ciclos": 1}})
    assert estado == 200
    assert llamar("/api/mover", {"pose": {"BASE": 100}})[0] == 409  # ocupado
    assert esperar(lambda: servicio._operador and servicio._operador.pregunta_actual)
    assert llamar("/api/pruebas/responder", {"valor": True})[0] == 200
    assert esperar(lambda: servicio.corrida is None)
    reportes = llamar("/api/reportes")[1]
    assert len(reportes) == 1 and reportes[0]["aprobado"] is True


def test_parada_durante_corrida_cancela(web):
    llamar, servicio = web
    llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    llamar("/api/pruebas/ejecutar", {"ids": ["recorrido", "gripper"], "automatico": True, "opciones": {}})
    assert esperar(lambda: servicio.corrida and servicio.corrida["actual"] == "recorrido")
    time.sleep(0.5)
    llamar("/api/parar", {})
    assert esperar(lambda: servicio.corrida is None)
    datos = llamar(f"/api/reportes/{llamar('/api/reportes')[1][0]['nombre']}")[1]
    assert [r["id"] for r in datos["resultados"]] == ["recorrido"]
    assert datos["resultados"][0]["veredicto"] == "ERROR"
    assert "Cancelada" in datos["resultados"][0]["detalle"]


def test_calibracion(web):
    llamar, servicio = web
    llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    arts = llamar("/api/resumen")[1]["articulaciones"]
    arts["BRAZO"] = {"min": 40, "max": 140, "home": 90}
    estado, r = llamar("/api/calibracion", {"articulaciones": arts})
    assert estado == 200 and r["BRAZO"]["min"] == 40
    assert servicio.brazo.limites("BRAZO") == (40, 140, 90)
    arts["BRAZO"] = {"min": 140, "max": 40, "home": 90}
    assert llamar("/api/calibracion", {"articulaciones": arts})[0] == 400
    assert servicio.config.articulaciones["BRAZO"].min == 40  # el archivo no se tocó


def test_probar_calibracion_fuera_de_limites(web):
    llamar, servicio = web
    llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    assert llamar("/api/calibracion/probar", {"articulacion": "BRAZO", "grados": 160})[0] == 200
    assert esperar(lambda: servicio.estado["posiciones"]["BRAZO"] == 160)
    assert servicio.brazo.limites("BRAZO") == (30, 140, 90)  # los límites volvieron


def test_reporte_inexistente_y_rutas_raras(web):
    llamar, _ = web
    assert llamar("/api/reportes/..%2F..%2Fetc")[0] == 404
    assert llamar("/api/nada")[0] == 404


def test_seguir_en_vivo(web):
    llamar, servicio = web
    llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    for v in range(90, 130, 4):  # como un deslizador que se arrastra
        assert llamar("/api/seguir", {"pose": {"BASE": v}})[0] == 200
    assert esperar(lambda: servicio.estado["posiciones"]["BASE"] == 126 and not servicio.estado["moviendo"])
    assert llamar("/api/seguir", {"pose": {"BRAZO": 170}})[0] == 502  # fuera de límite


def test_metricas_y_aceleracion(web):
    llamar, servicio = web
    llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    assert llamar("/api/aceleracion", {"grados_s2": 480})[0] == 200
    assert servicio.brazo.conexion.firmware.aceleracion == 480
    assert llamar("/api/aceleracion", {"grados_s2": 1})[0] == 502  # fuera de rango en el firmware
    assert esperar(lambda: servicio.metricas["latencia_ms"] is not None)
    r = llamar("/api/resumen")[1]
    assert r["metricas"]["conectado_desde"] is not None


def test_sensores_llegan_a_la_web(web):
    llamar, servicio = web
    from eezybot.simulador import SENSOR_MV0, SENSOR_MV_GRADO, SERVO_SESGO
    _, r = llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    assert r["con_sensores"] is True
    assert llamar("/api/mover", {"pose": {"BASE": 120}, "ms": 0})[0] == 200
    esperado = int(SENSOR_MV0[0] + SENSOR_MV_GRADO[0] * (120 + SERVO_SESGO[0]) + 0.5)
    assert esperar(lambda: servicio.sensores and servicio.sensores["BASE"] == esperado)
    assert llamar("/api/resumen")[1]["sensores"]["BASE"] == esperado
    llamar("/api/desconectar", {})
    assert llamar("/api/resumen")[1]["con_sensores"] is False

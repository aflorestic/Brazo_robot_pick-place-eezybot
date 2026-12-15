"""PID externo de BASE, BRAZO y ANTEBRAZO (firmware 0.3): simulador, indicadores, ensayo y web.

La comparación con el firmware compilado está en herramientas/firmware_en_pc/verificar.py (CASOS_PID).
"""
import json
import math
import queue
import time

import pytest

from eezybot import Brazo, cargar_config, pid
from eezybot.protocolo import ErrorRobot
from eezybot.simulador import PID_ZONA, SENSOR_MV0, SENSOR_MV_GRADO, SERVO_SESGO, ConexionSimulada, FirmwareSimulado

from .test_web import esperar, web  # noqa: F401  (el fixture del servidor)


def cal_exacta(i: int, g1: int, g2: int) -> pid.Calibracion:
    """La calibración que daría un transportador perfecto con el sensor simulado."""
    mv = lambda g: int(SENSOR_MV0[i] + SENSOR_MV_GRADO[i] * g + 0.5)  # noqa: E731
    return pid.Calibracion(mv(g1), g1, mv(g2), g2)


def correr(fw: FirmwareSimulado, desde_ms: float, hasta_ms: float) -> list[str]:
    eventos = []
    t = desde_ms
    while t < hasta_ms:
        t += 20
        eventos += fw.actualizar(t)
    return eventos


def medido(fw: FirmwareSimulado, t: float, i: int) -> float:
    return float(fw.procesar("PIDSTAT", t)[-1].split()[5 + i])


@pytest.mark.parametrize("i,art,g1,g2", [(0, "BASE", 60, 120), (1, "BRAZO", 60, 120), (2, "ANTEBRAZO", 100, 170)])
def test_el_pid_quita_el_error_del_servo(i, art, g1, g2):
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    assert fw.procesar(cal_exacta(i, g1, g2).orden(art), 0)[-1] == "OK"
    correr(fw, 0, 2000)
    sin_pid = fw.procesar(f"LIMITS {art}", 2000)[-1].split()[4]   # el home
    error_sin = float(sin_pid) - medido(fw, 2000, i)
    assert abs(error_sin - (-SERVO_SESGO[i])) < 0.3     # el servo simulado se queda corto
    assert fw.procesar(f"PID {art} 1 1 0", 2000)[-1] == "OK"
    correr(fw, 2000, 8000)
    assert abs(float(sin_pid) - medido(fw, 8000, i)) < PID_ZONA + 0.1   # un error menor que PID_ZONA no se corrige
    # La corrección es la orden menos la referencia: lo que le faltaba al servo.
    p = fw.procesar("PIDSTAT", 8000)[-1].split()
    assert p[1][i] == "1"
    assert abs(float(p[8 + i]) - float(p[2 + i]) + SERVO_SESGO[i]) < PID_ZONA + 0.1


def test_pid_respeta_limites_y_codo():
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    fw.procesar("LIMITS ANTEBRAZO 80 150 150", 0)
    fw.procesar(cal_exacta(2, 100, 170).orden("ANTEBRAZO"), 0)
    fw.procesar("PID ANTEBRAZO 5 5 0", 400)
    correr(fw, 400, 5000)
    assert float(fw.procesar("PIDSTAT", 5000)[-1].split()[10]) <= 150   # el home es el tope: no lo pasa
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    fw.procesar("MOVEALL 90 90 120 0 0", 0)    # codo = 210 (la suma), justo en el mínimo
    fw.procesar(cal_exacta(2, 100, 170).orden("ANTEBRAZO"), 0)
    fw.procesar("PID ANTEBRAZO 5 5 0", 400)    # el servo se queda 3° arriba: el PID quiere bajarlo
    correr(fw, 400, 5000)
    orden = float(fw.procesar("PIDSTAT", 5000)[-1].split()[10])
    assert orden >= 120                         # ni un grado más cerca del choque


def test_stop_y_sensor_imposible_apagan_el_pid():
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    fw.procesar(cal_exacta(0, 60, 120).orden("BASE"), 0)
    fw.procesar("PID BASE 1 1 0", 400)
    fw.procesar("STOP", 500)
    assert fw.procesar("PIDSTAT", 500)[-1].startswith("PIDS 000")
    assert fw.procesar("PID BASE 1 1 0", 600)[-1] == "ERR STOPPED"
    fw.procesar("ENABLE", 700)
    # Una calibración equivocada: lo medido queda lejísimos de la referencia.
    fw.procesar("CAL BASE 3000 10 4000 20", 800)
    assert fw.procesar("PID BASE 1 1 0", 1200)[-1].startswith("ERR SENSOR BASE")
    fw.procesar("STOP", 1250)
    fw.procesar("ENABLE", 1260)
    assert fw.procesar("PID BASE 1 1 0", 1300)[-1] == "OK"   # en la espera tras ENABLE todavía no revisa
    eventos = correr(fw, 1300, 2000)
    assert sum(e.startswith("EVT SENSOR BASE") for e in eventos) == 1
    assert fw.procesar("STATUS", 2000)[-1].endswith("STOP 0")       # los servos siguen encendidos
    assert fw.procesar("PIDSTAT", 2000)[-1].startswith("PIDS 000")  # solo se apagó el PID


def test_sin_ads_no_hay_pid():
    fw = FirmwareSimulado(sensores=False)
    for orden in ("CAL BASE 1000 90 2000 180", "PID BASE 1 0 0", "PIDSTAT"):
        assert fw.procesar(orden, 0)[-1] == "ERR NOSENSOR"


def test_parsear_pidstat():
    e = pid.parsear_pidstat("PIDS 100 90.0 90.0 150.0 88.2 NA NA 91.6 90.0 150.0")
    assert e.encendido == {"BASE": True, "BRAZO": False, "ANTEBRAZO": False}
    assert e.medido == {"BASE": 88.2, "BRAZO": None, "ANTEBRAZO": None}
    assert e.orden["BASE"] == 91.6
    for malo in ("PIDS 10 1 2 3 4 5 6 7 8 9", "PIDS 102 1 2 3 4 5 6 7 8 9", "POS 1 2", "PIDS 100 a 2 3 4 5 6 7 8 9"):
        with pytest.raises(ErrorRobot):
            pid.parsear_pidstat(malo)


def test_calibracion_y_ganancias_se_validan():
    c = pid.Calibracion(1000, 90, 2000, 180)
    assert c.grados(1500) == 135 and c.mv(135) == 1500
    for malos in ((1000, 90, 1050, 180), (1000, 90, 2000, 95), (5000, 90, 2000, 180)):
        with pytest.raises(ValueError):
            pid.Calibracion(*malos)
    for malas in ((6, 0, 0), (1, 0, 1), (math.nan, 0, 0), (-1, 0, 0)):
        with pytest.raises(ValueError):
            pid.validar_ganancias(*malas)
    with pytest.raises(ValueError):
        pid.validar_ganancias(1, 1, 0, 0)


def test_metricas_de_un_escalon():
    t = [i * 0.1 for i in range(31)]          # 3 s
    ref = [110.0] * len(t)
    # Sube de 80 a 112 (se pasa 2°) y se asienta en 110.
    med = [80, 90, 100, 108, 112, 111, 110.5] + [110.0] * 24
    m = pid.metricas(t, ref, med, desde=80, tolerancia=1.0)
    assert m["error_max"] == 30
    assert m["error_final"] == 0
    assert m["sobreimpulso_pct"] == pytest.approx(2 / 30 * 100)
    assert m["tiempo_establecimiento_s"] == pytest.approx(0.5)
    assert m["tiempo_subida_s"] == pytest.approx(0.3 - 0.1)   # 10 % (83°) en 0,1 s y 90 % (107°) en 0,3 s
    nunca = pid.metricas(t, ref, [100.0] * len(t), desde=80, tolerancia=1.0)
    assert nunca["tiempo_establecimiento_s"] is None and not nunca["dentro_tolerancia"]


def test_ensayo_con_y_sin_pid_en_el_simulador():
    brazo = Brazo(ConexionSimulada(escala=10), cargar_config("tests/calibracion_pruebas.json"))
    brazo.conectar()
    brazo.aplicar_config()
    brazo.habilitar()
    aj = pid.AjusteArticulacion(cal=cal_exacta(0, 60, 120), kp=1, ki=1, kd=0, tolerancia=1.5)
    pid.aplicar(brazo, pid.AjustePid({"BASE": aj, "BRAZO": pid.AjusteArticulacion(), "ANTEBRAZO": pid.AjusteArticulacion()}))
    r = pid.ensayo(brazo, "BASE", 80, 110, aj)
    sin, con = r["SIN_PID_EXTERNO"]["metricas"], r["CON_PID_EXTERNO"]["metricas"]
    assert sin["error_final"] == pytest.approx(-SERVO_SESGO[0], abs=0.3)
    assert abs(con["error_final"]) < PID_ZONA + 0.1 and con["dentro_tolerancia"] and not sin["dentro_tolerancia"]
    assert con["mae"] < sin["mae"]
    assert brazo.comando("PIDSTAT").startswith("PIDS 000")   # lo deja apagado
    texto = pid.csv_ensayo("BASE", r, aj)
    filas = texto.strip().splitlines()
    assert filas[0] == ",".join(pid.COLUMNAS_CSV)
    assert {f.split(",")[2] for f in filas[1:]} == set(pid.MODOS)


def test_firmware_con_pid():
    assert pid.firmware_con_pid({"firmware": "EEZYBOT-FW", "version": "0.3"})
    assert not pid.firmware_con_pid({"firmware": "EEZYBOT-FW", "version": "0.2"})
    assert not pid.firmware_con_pid({"firmware": "LAB-DINAMICA", "version": "1.2"})
    assert not pid.firmware_con_pid(None)


def test_pid_desde_la_web(web):  # noqa: F811
    llamar, servicio = web
    _, r = llamar("/api/conectar", {"modo": "sim"})
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    assert r["con_pid"] is True
    assert llamar("/api/pid/encender", {"articulacion": "BASE", "encender": True})[0] == 400   # sin calibrar
    assert llamar("/api/pid/punto", {"articulacion": "GRIPPER", "numero": 1, "grados": 10})[0] == 400
    # Calibrar la base: dos poses y el ángulo "real" que da el servo simulado (se queda 3° corto).
    for n, g in ((1, 60), (2, 120)):
        assert llamar("/api/mover", {"pose": {"BASE": g}, "ms": 0})[0] == 200
        assert esperar(lambda g=g: servicio.estado_pid and abs(servicio.estado_pid["orden"]["BASE"] - g) < 0.1)
        time.sleep(0.6)   # que el servo simulado llegue
        estado, cuerpo = llamar("/api/pid/punto", {"articulacion": "BASE", "numero": n, "grados": g + int(SERVO_SESGO[0])})
        assert estado == 200, cuerpo
    cal = servicio.ajuste_pid.articulaciones["BASE"].cal
    assert cal is not None and (servicio.ajuste_pid.ruta).exists()
    assert llamar("/api/pid/ganancias", {"articulacion": "BASE", "kp": 9, "ki": 0, "kd": 0, "tolerancia": 2})[0] == 400
    assert llamar("/api/pid/ganancias", {"articulacion": "BASE", "kp": 1, "ki": 1, "kd": 0, "tolerancia": 1.5})[0] == 200
    assert llamar("/api/pid/encender", {"articulacion": "BASE", "encender": True})[0] == 200
    assert esperar(lambda: servicio.estado_pid["encendido"]["BASE"])
    assert llamar("/api/pid/encender", {"articulacion": "BASE", "encender": False})[0] == 200
    assert llamar("/api/pid/ensayo", {"articulacion": "BASE", "desde": 80, "hasta": 82})[0] == 400   # muy chico
    cola = servicio.difusor.suscribir()
    assert llamar("/api/pid/ensayo", {"articulacion": "BASE", "desde": 80, "hasta": 110})[0] == 200
    assert llamar("/api/mover", {"pose": {"BASE": 90}})[0] == 409   # ocupado
    fin = None
    while fin is None:
        try:
            m = json.loads(cola.get(timeout=30))
        except queue.Empty:
            break
        if m["tipo"] == "pid_fin":
            fin = m
    assert fin and fin["error"] is None, fin
    assert fin["metricas"]["CON_PID_EXTERNO"]["mae"] < fin["metricas"]["SIN_PID_EXTERNO"]["mae"]
    assert fin["simulado"] and fin["archivo"].endswith("_simulador.csv")
    assert fin["csv"].startswith("tiempo_ms,")


# ---------------------------------------------------------------------------------------------- barrido automático
def test_angulos_y_recta_del_barrido():
    assert pid.angulos_barrido(30, 150, 30) == [30, 60, 90, 120, 150]
    assert pid.angulos_barrido(150, 100, 20) == [150, 130, 110, 100]
    for malo in ((90, 95, 2), (30, 150, 1), (30, 150, 90)):
        with pytest.raises(ValueError):
            pid.angulos_barrido(*malo)
    r = pid.recta_barrido([(g, 500 + 10.2 * g) for g in (30, 60, 90, 120)])
    assert r["mv_por_grado"] == pytest.approx(10.2) and r["mv_en_0"] == pytest.approx(500) and r["r2"] == pytest.approx(1)
    cal = pid.calibracion_de_recta(r, 120, 30)
    assert (cal.g1, cal.g2) == (30, 120) and cal.grados(500 + 10.2 * 75) == pytest.approx(75, abs=0.1)
    with pytest.raises(ValueError, match="casi no cambió"):   # el sensor del brazo de Alex al principio
        pid.calibracion_de_recta(pid.recta_barrido([(g, 1200 + 0.3 * g) for g in (30, 60, 90)]), 30, 90)


def test_barrido_en_el_simulador():
    brazo = Brazo(ConexionSimulada(escala=20), cargar_config("tests/calibracion_pruebas.json"))
    brazo.conectar()
    brazo.aplicar_config()
    brazo.habilitar()
    vistos = []
    puntos = pid.barrido(brazo, "BASE", pid.angulos_barrido(30, 150, 30), al_medir=vistos.append)
    assert vistos == puntos and [p["grados"] for p in puntos] == [30, 60, 90, 120, 150]
    r = pid.recta_barrido([(p["grados"], p["mv"]) for p in puntos])
    assert r["mv_por_grado"] == pytest.approx(SENSOR_MV_GRADO[0], rel=0.02) and r["r2"] > 0.999
    cal = pid.calibracion_de_recta(r, 30, 150)
    # El ángulo es el ordenado: el servo simulado se queda corto y la calibración lo absorbe.
    mv_en_90 = SENSOR_MV0[0] + SENSOR_MV_GRADO[0] * (90 + SERVO_SESGO[0])
    assert cal.grados(mv_en_90) == pytest.approx(90, abs=0.6)
    assert brazo.comando("PIDSTAT").startswith("PIDS 000")
    texto = pid.csv_barrido("BASE", puntos, r).strip().splitlines()
    assert texto[0].startswith("articulacion,angulo_orden_deg,voltaje_mV") and len(texto) == 6


def test_barrido_desde_la_web(web):  # noqa: F811
    llamar, servicio = web
    assert llamar("/api/conectar", {"modo": "sim"})[0] == 200
    assert llamar("/api/pid/barrido", {"articulacion": "BASE", "desde": 60, "hasta": 120, "paso": 20})[0] == 400  # detenido
    llamar("/api/habilitar", {})
    assert llamar("/api/pid/barrido", {"articulacion": "GRIPPER"})[0] == 400
    assert llamar("/api/pid/barrido", {"articulacion": "BRAZO", "desde": 0, "hasta": 90})[0] == 400   # fuera del límite
    cola = servicio.difusor.suscribir()
    estado, r = llamar("/api/pid/barrido", {"articulacion": "BASE", "desde": 60, "hasta": 120, "paso": 20})
    assert estado == 200 and r["barrido"]["total"] == 4, r
    assert llamar("/api/mover", {"pose": {"BASE": 90}})[0] == 409   # ocupado
    fin = None
    while fin is None:
        try:
            m = json.loads(cola.get(timeout=30))
        except queue.Empty:
            break
        if m["tipo"] == "pid_barrido_fin":
            fin = m
    assert fin and fin["error"] is None, fin
    assert len(fin["puntos"]) == 4 and fin["recta"]["r2"] > 0.999
    assert fin["simulado"] and fin["archivo"].endswith("_barrido_BASE_simulador.csv")
    assert servicio.ajuste_pid.articulaciones["BASE"].cal.lista() == fin["cal"]
    assert servicio.barrido_pid is None and llamar("/api/pid")[1]["ultimo_barrido"]["cal"] == fin["cal"]
    assert esperar(lambda: servicio.estado["posiciones"]["BASE"] == 90)   # volvió a donde estaba (HOME)


def test_transportador_corrige_el_barrido():
    """El barrido absorbe el error fijo del servo; una medida con transportador lo devuelve y el PID vuelve a verlo."""
    brazo = Brazo(ConexionSimulada(escala=20), cargar_config("tests/calibracion_pruebas.json"))
    brazo.conectar()
    brazo.aplicar_config()
    brazo.habilitar()
    puntos = pid.barrido(brazo, "BASE", pid.angulos_barrido(30, 150, 30))
    cal = pid.calibracion_de_recta(pid.recta_barrido([(p["grados"], p["mv"]) for p in puntos]), 30, 150)
    brazo.mover("BASE", 90)
    time.sleep(0.1)
    mv = brazo.sensores()["BASE"]
    assert cal.grados(mv) == pytest.approx(90, abs=0.6)              # el barrido cree que está en 90
    real = 90 + SERVO_SESGO[0]                                        # lo que diría el transportador
    corregida = cal.corregida(mv, real)
    assert corregida.grados(mv) == pytest.approx(real, abs=0.15)
    assert corregida.mv_por_grado == pytest.approx(cal.mv_por_grado, rel=0.01)
    with pytest.raises(ValueError):
        cal.corregida(mv, 200)
    aj = pid.AjusteArticulacion(cal=corregida, kp=1, ki=1, kd=0, tolerancia=1.5)
    brazo.comando(corregida.orden("BASE"))
    r = pid.ensayo(brazo, "BASE", 80, 110, aj)
    sin, con = r["SIN_PID_EXTERNO"]["metricas"], r["CON_PID_EXTERNO"]["metricas"]
    assert sin["error_final"] == pytest.approx(-SERVO_SESGO[0], abs=0.6) and abs(con["error_final"]) < 0.6


def test_corregir_desde_la_web(web):  # noqa: F811
    llamar, servicio = web
    assert llamar("/api/conectar", {"modo": "sim"})[0] == 200
    llamar("/api/habilitar", {})
    assert llamar("/api/pid/corregir", {"articulacion": "BASE", "grados": 87})[0] == 400   # sin calibrar
    servicio.ajuste_pid.articulaciones["BASE"].cal = pid.Calibracion(*cal_exacta(0, 60, 120).lista())
    estado, r = llamar("/api/pid/corregir", {"articulacion": "BASE", "grados": 85})
    assert estado == 200, r
    c = r["correcciones"]["BASE"]
    assert c["grados"] == 85 and c["diferencia"] == pytest.approx(85 - c["antes"], abs=0.11)
    assert servicio.ajuste_pid.articulaciones["BASE"].cal.grados(servicio.sensores["BASE"]) == pytest.approx(85, abs=0.5)


# ---------------------------------------------------------------------------------------------- revisión del 10 dic
def test_escalon_grande_con_pid_no_apaga_el_pid():
    """Un escalón de 90° con MOVE ... 0: antes el PID veía el recorrido como «lejos» y se apagaba (EVT SENSOR)."""
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)
    assert fw.procesar(cal_exacta(0, 30, 170).orden("BASE"), 0)[-1] == "OK"
    fw.procesar("MOVE BASE 40 0", 0)
    correr(fw, 0, 1500)
    assert fw.procesar("PID BASE 0.5 1.5 0", 1500)[-1] == "OK"
    correr(fw, 1500, 3000)
    fw.procesar("MOVE BASE 130 0", 3000)
    eventos = correr(fw, 3000, 6000)
    assert not [e for e in eventos if e.startswith("EVT")], eventos
    p = fw.procesar("PIDSTAT", 6000)[-1].split()
    assert p[1][0] == "1" and abs(130 - medido(fw, 6000, 0)) < PID_ZONA + 0.1


def test_en_camino_el_pid_no_empuja_de_mas():
    """Mientras el servo va hacia la referencia nueva el PID solo suma lo aprendido: la orden no salta 15° de más."""
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)
    fw.procesar(cal_exacta(1, 40, 140).orden("BRAZO"), 0)
    fw.procesar("MOVE BRAZO 75 0", 0)
    correr(fw, 0, 1500)
    fw.procesar("PID BRAZO 1 1 0", 1500)
    correr(fw, 1500, 4000)
    aprendido = float(fw.procesar("PIDSTAT", 4000)[-1].split()[9]) - 75   # la corrección del error fijo
    fw.procesar("MOVE BRAZO 105 0", 4000)
    peor = 0.0
    for t in range(4020, 4300, 20):
        fw.actualizar(t)
        p = fw.procesar("PIDSTAT", t)[-1].split()
        peor = max(peor, float(p[9]) - 105)
    assert peor <= aprendido + 0.5   # antes: hasta +15 (la corrección al tope)


def test_sensor_pegado_se_sigue_detectando():
    """Si el sensor no se mueve, el PID se apaga igual (pasado el camino), sin soltar los servos."""
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)
    fw.procesar(cal_exacta(0, 30, 170).orden("BASE"), 0)
    correr(fw, 0, 1000)
    fw.procesar("PID BASE 1 1 0", 1000)
    correr(fw, 1000, 1500)
    fijo, original = fw._mv(0), fw._mv
    fw._mv = lambda i: fijo if i == 0 else original(i)   # el potenciómetro de la base deja de cambiar
    fw.procesar("MOVE BASE 160 0", 1500)
    eventos = correr(fw, 1500, 4000)
    assert any(e.startswith("EVT SENSOR BASE") for e in eventos)
    assert fw.procesar("STATUS", 4000)[-1].endswith("STOP 0")


def test_metricas_no_confunden_una_oscilacion_con_quieto():
    t = [k * 0.02 for k in range(151)]
    ref = [30.0] * len(t)
    oscila = [30 + 3 * (1 if k % 10 < 5 else -1) for k in range(len(t))]   # ±3° alrededor del destino
    m = pid.metricas(t, ref, oscila, 0, 2)
    assert m["tiempo_establecimiento_s"] is None and not m["dentro_tolerancia"]
    pico = [30.0] * len(t)
    pico[-3] = 33   # un solo pico del sensor
    m = pid.metricas(t, ref, pico, 0, 2)
    assert m["tiempo_establecimiento_s"] == 0 and m["dentro_tolerancia"]


def test_recta_de_un_sensor_pegado_no_vale():
    with pytest.raises(ValueError, match="casi no cambió"):
        pid.recta_barrido([(40, 1500), (60, 1500), (80, 1500)])


def test_ready_con_basura_y_respuestas_corridas():
    from eezybot.protocolo import es_espontanea, es_ready
    assert es_ready("\x8a\x1f\x9cREADY EEZYBOT-FW 0.4") and es_espontanea("xxREADY EEZYBOT-FW 0.4")
    assert not es_ready("OK")
    conexion = ConexionSimulada()
    brazo = Brazo(conexion, cargar_config())
    brazo.conectar()
    conexion._cola.append("OK")   # la respuesta tardía de una orden que ya se dio por perdida
    conexion._cola.append("\xff\xfeREADY EEZYBOT-FW 0.4")
    assert brazo.comando("PING") == "PONG"
    assert brazo.reinicios == 1


def test_web_revisa_la_calibracion_y_no_desconecta_en_un_ensayo(web):  # noqa: F811
    llamar, servicio = web
    assert llamar("/api/conectar", {"modo": "sim"})[0] == 200
    llamar("/api/habilitar", {})
    assert esperar(lambda: servicio.sensores and servicio.estado and not servicio.estado["moviendo"])
    # Una calibración que no corresponde (la pendiente de antes de arreglar el ADS1115): 6,6 mV/° en el antebrazo.
    servicio.ajuste_pid.articulaciones["ANTEBRAZO"].cal = pid.Calibracion(400, 100, 862, 170)
    servicio.brazo.comando(servicio.ajuste_pid.articulaciones["ANTEBRAZO"].cal.orden("ANTEBRAZO"))
    estado, r = llamar("/api/pid/encender", {"articulacion": "ANTEBRAZO", "encender": True})
    assert estado == 400 and "no cuadra" in r["error"], r
    # Corregir con un ángulo muy lejos de lo que marca el sensor: se rechaza.
    servicio.ajuste_pid.articulaciones["BASE"].cal = pid.Calibracion(*cal_exacta(0, 60, 120).lista())
    servicio.brazo.comando(servicio.ajuste_pid.articulaciones["BASE"].cal.orden("BASE"))
    estado, r = llamar("/api/pid/corregir", {"articulacion": "BASE", "grados": 60})
    assert estado == 400 and "demasiado" in r["error"], r
    # Con un ensayo en curso no se desconecta ni se cambian las ganancias.
    assert llamar("/api/pid/ensayo", {"articulacion": "BASE", "desde": 80, "hasta": 110})[0] == 200
    assert llamar("/api/desconectar", {})[0] == 409
    assert llamar("/api/pid/ganancias", {"articulacion": "BASE", "kp": 1, "ki": 1, "kd": 0, "tolerancia": 2})[0] == 409
    llamar("/api/pid/cancelar", {})
    assert esperar(lambda: servicio.ensayo_pid is None, 30)

import random

import pytest

from eezybot import Brazo, ConexionSimulada, ErrorComando, SinRespuesta
from eezybot.simulador import FirmwareSimulado


def test_conectar_aplica_calibracion(brazo, config):
    assert brazo.info["version"] == "0.4"
    for art, lim in config.articulaciones.items():
        assert brazo.limites(art) == (lim.min, lim.max, lim.home)


def test_mover_y_estado(brazo):
    estado = brazo.mover("BASE", 120, ms=400)
    assert estado.posiciones["BASE"] == 120
    assert not estado.moviendo


def test_movimiento_es_gradual(brazo):
    brazo.mover("BASE", 0)
    brazo.mover("BASE", 180, ms=2000, esperar=False)
    brazo.reloj.dormir(1.0)
    medio = brazo.estado()
    assert medio.moviendo and 0 < medio.posiciones["BASE"] < 180
    assert brazo.esperar_quieto().posiciones["BASE"] == 180


def test_mover_varias_conserva_las_no_nombradas(brazo):
    estado = brazo.mover_varias({"BASE": 60, "BRAZO": 110})
    assert estado.posiciones == {"BASE": 60, "BRAZO": 110, "ANTEBRAZO": 150, "GRIPPER": 0}


def test_limite_rechazado(brazo):
    with pytest.raises(ErrorComando) as e:
        brazo.mover("BRAZO", 170)
    assert e.value.codigo == "LIMIT"
    assert e.value.parametros == ["BRAZO", "30", "140"]


def test_stop_bloquea_hasta_enable(brazo):
    brazo.parar()
    assert brazo.estado().detenido
    with pytest.raises(ErrorComando) as e:
        brazo.mover("BASE", 100)
    assert e.value.codigo == "STOPPED"
    brazo.habilitar()
    assert brazo.mover("BASE", 100).posiciones["BASE"] == 100


def test_gripper_usa_limites(brazo, config):
    assert brazo.gripper(abrir=True).posiciones["GRIPPER"] == config.articulaciones["GRIPPER"].max
    assert brazo.gripper(abrir=False).posiciones["GRIPPER"] == config.articulaciones["GRIPPER"].min


def test_watchdog_emite_evento(brazo):
    brazo.watchdog(200)
    assert "EVT WATCHDOG" in brazo.escuchar(0.5)
    assert brazo.estado().detenido


def test_reinicio_detectado_y_comando_perdido(brazo):
    brazo.conexion.reinicio_cada = brazo.conexion._comandos + 1
    with pytest.raises(SinRespuesta):
        brazo.ping()
    assert brazo.reinicios == 1


@pytest.mark.parametrize(
    "linea, esperado",
    [
        ("HOLA", "ERR CMD"),
        ("MOVE CODO 10", "ERR ART"),
        ("MOVE BASE diez", "ERR ARGS"),
        ("MOVE BASE 10 -5", "ERR ARGS"),
        ("MOVEALL 90 90 150", "ERR ARGS"),
        ("GRIP MEDIO", "ERR ARGS"),
        ("SPEED 0", "ERR RANGO"),
        ("LIMITS BASE 100 50", "ERR RANGO"),
        ("WATCHDOG 50", "ERR RANGO"),
        ("move 0 45", "OK"),
        ("X" * 70, "ERR LINEA_LARGA"),
    ],
)
def test_firmware_simulado_valida_argumentos(linea, esperado):
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    assert fw.procesar(linea, 0.0)[-1] == esperado


def test_seguimiento_llega_sin_pasarse(brazo):
    brazo.seguir({"BASE": 150})
    maximo = 0
    while True:
        estado = brazo.estado()
        maximo = max(maximo, estado.posiciones["BASE"])
        if not estado.moviendo:
            break
        brazo.reloj.dormir(0.05)
    assert estado.posiciones["BASE"] == 150 and maximo <= 150


def test_seguimiento_cambia_de_objetivo_sin_frenar(brazo):
    fw = brazo.conexion.firmware
    brazo.seguir({"BASE": 170})
    brazo.reloj.dormir(0.6)
    brazo.estado()
    v_antes = fw.vel[0]
    brazo.seguir({"BASE": 175})  # objetivo nuevo en la misma dirección
    brazo.estado()
    assert v_antes > 30 and fw.vel[0] >= v_antes * 0.9  # sigue rápido, no vuelve a cero


def test_seguimiento_respeta_limites_y_stop(brazo):
    with pytest.raises(ErrorComando):
        brazo.seguir({"BRAZO": 170})
    brazo.seguir({"BASE": 0})
    brazo.parar()
    with pytest.raises(ErrorComando) as e:
        brazo.seguir({"BASE": 10})
    assert e.value.codigo == "STOPPED"


def test_codo_rechaza_combinaciones_que_chocan(brazo, config):
    assert brazo.codo() == (config.codo.min, config.codo.max)
    # El codo es la suma ANTEBRAZO + BRAZO, entre 210 y 327; el reposo (90 y 150) suma 240.
    for intento in (lambda: brazo.mover("ANTEBRAZO", 110), lambda: brazo.mover_varias({"BRAZO": 30, "ANTEBRAZO": 170}),
                    lambda: brazo.seguir({"BRAZO": 40, "ANTEBRAZO": 160})):
        with pytest.raises(ErrorComando) as e:
            intento()
        assert e.value.parametros == ["CODO", "210", "327"]
    assert brazo.mover_varias({"BRAZO": 60, "ANTEBRAZO": 150}).posiciones["BRAZO"] == 60


def test_codo_nunca_se_sale_en_el_camino():
    """Órdenes al azar: en ningún momento del recorrido hay una combinación que choca, y siempre termina."""
    azar = random.Random(7)
    fw, t = FirmwareSimulado(), 0.0
    fw.procesar("ENABLE", t)  # arranca con los servos sueltos
    for _ in range(1500):
        b, a, g = azar.randint(30, 140), azar.randint(80, 180), azar.randint(0, 180)
        orden = azar.choice([f"TRACK {g} {b} {a} 0"] * 4 + [f"MOVEALL {g} {b} {a} 0", f"MOVE BRAZO {b}", f"MOVE ANTEBRAZO {a}", "HOME"])
        respuesta = fw.procesar(orden, t)[-1]
        assert respuesta == "OK" or respuesta.startswith("ERR LIMIT CODO")
        for _ in range(azar.choice([2, 10, 60, 400])):
            t += 20
            fw.actualizar(t)
            assert fw.codo_min - 1e-6 <= fw.pos[2] + fw.pos[1] <= fw.codo_max + 1e-6, orden
    fw.actualizar(t + 20000)
    assert " MOV 0 " in fw.procesar("STATUS", t + 20000)[-1]


def test_codo_acompana_hasta_que_hay_lugar():
    """El brazo baja rápido y el antebrazo recién sube: lo espera pegado al tope (suma 210), sin frenar en seco."""
    fw = FirmwareSimulado()
    fw.procesar("ENABLE", 0.0)  # arranca con los servos sueltos
    fw.procesar("MOVEALL 90 140 100 0 0", 0)
    fw.procesar("TRACK 90 110 100 0", 0)
    fw.actualizar(460)
    assert fw.vel[1] < -50
    assert fw.procesar("TRACK 90 30 180 0", 460)[-1] == "OK"
    en_el_tope = []
    for t in range(480, 6000, 20):
        fw.actualizar(t)
        if fw.siguiendo[1] and fw.pos[2] + fw.pos[1] < 211.3:
            en_el_tope.append(abs(fw.vel[1]))
    assert en_el_tope and max(en_el_tope) > 30
    assert fw.pos[1:3] == [30, 180] and not any(fw.siguiendo)


def test_firmware_anterior_sin_codo(config):
    conexion = ConexionSimulada(escala=100)
    original = conexion.firmware._cmd_limits
    conexion.firmware._cmd_limits = lambda args, ahora: "ERR ART" if args[0] == "CODO" else original(args, ahora)
    with Brazo(conexion, config) as b:
        b.habilitar()
        assert b.sin_codo and b.mover("BASE", 100).posiciones["BASE"] == 100


def test_arranca_con_los_servos_sueltos(config):
    """Firmware 0.3: al encender nada se mueve hasta ENABLE, y entonces cada servo va a su HOME."""
    fw = FirmwareSimulado()
    assert fw.arrancar(0.0) == ["", "READY EEZYBOT-FW 0.4"]
    assert fw.procesar("STATUS", 0.0)[-1].endswith("STOP 1")
    assert fw.procesar("MOVE BASE 100", 0.0)[-1] == "ERR STOPPED"
    assert fw.procesar("ENABLE", 0.0)[-1] == "OK"
    assert fw.procesar("STATUS", 10.0)[-1] == "POS 90 90 150 0 MOV 0 STOP 0"
    with Brazo(ConexionSimulada(escala=100), config) as b:
        assert b.estado().detenido             # conectar no los activa: eso es decisión de quien usa el robot

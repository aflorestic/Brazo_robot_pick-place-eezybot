"""Cinemática directa e inversa (eezybot/cinematica.py), su comando en la CLI y su ruta en la web.

Los valores esperados salen de GEOMETRIA y de la calibración de pruebas, no de números fijos: si se recalibra el
brazo (como pide la guía), los tests siguen valiendo.
"""
import io
import json
import math
import random
import re
from dataclasses import replace

import pytest

import eezybot.cli as cli
from eezybot.cinematica import ARTICULACIONES_BRAZO, GEOMETRIA, FueraDeAlcance, directa, inversa
from eezybot.cli import main
from eezybot.config import RAIZ, Codo

from .test_web import web  # noqa: F401  (fixture: servidor web con el simulador)


def poses_validas(config, paso=7):
    """Todas las poses (cada `paso` grados) que respetan los límites de cada articulación y el del codo."""
    lim = config.articulaciones
    for base in range(lim["BASE"].min, lim["BASE"].max + 1, 3 * paso):
        for brazo in range(lim["BRAZO"].min, lim["BRAZO"].max + 1, paso):
            for antebrazo in range(lim["ANTEBRAZO"].min, lim["ANTEBRAZO"].max + 1, paso):
                if config.codo.permite(brazo, antebrazo):
                    yield {"BASE": base, "BRAZO": brazo, "ANTEBRAZO": antebrazo}


def objetivo(config):
    """Una pose que se puede mandar, sacada de la calibración, y su punto (redondeado a 0,1 mm como se escribiría)."""
    lim, codo = config.articulaciones, config.codo
    base = lim["BASE"].home + (20 if lim["BASE"].home + 20 <= lim["BASE"].max else -20)
    brazo = (lim["BRAZO"].min + lim["BRAZO"].max) // 2
    desde, hasta = max(lim["ANTEBRAZO"].min, codo.min - brazo), min(lim["ANTEBRAZO"].max, codo.max - brazo)
    assert desde <= hasta
    pose = {"BASE": base, "BRAZO": brazo, "ANTEBRAZO": (desde + hasta) // 2}
    punto = [round(v, 1) for v in directa(pose)]
    assert inversa(*punto, config).pose == pose
    return pose, punto


def angulos(pose) -> str:
    """Cómo los escribe la CLI: 'BASE 91° · BRAZO 66° · ANTEBRAZO 115°'."""
    return " · ".join(f"{a} {pose[a]:g}°" for a in ARTICULACIONES_BRAZO)


def como_argumentos(valores) -> list[str]:
    return [f"{v:g}" for v in valores]


def pose_que_choca(config, exceso):
    """Pose dentro del rango de cada servo cuyo ANTEBRAZO + BRAZO se pasa del codo por `exceso` grados
    (positivo: por arriba del máximo; negativo: por debajo del mínimo)."""
    lim, codo = config.articulaciones, config.codo
    suma = codo.max + exceso if exceso > 0 else codo.min + exceso
    for brazo in range(lim["BRAZO"].min, lim["BRAZO"].max + 1):
        antebrazo = suma - brazo
        if lim["ANTEBRAZO"].min <= antebrazo <= lim["ANTEBRAZO"].max:
            return {"BASE": lim["BASE"].home, "BRAZO": brazo, "ANTEBRAZO": antebrazo}
    pytest.skip("con esta calibración no hay poses que choquen así en el codo")


# ------------------------------------------------------------------ directa
def test_reposo():
    # Al frente, brazo vertical y antebrazo horizontal: la pinza queda adelante, a la altura del codo menos lo
    # que baja la pinza. 1,9 mm a la derecha, porque los dedos no están centrados en el eje de la base.
    p = directa(GEOMETRIA.reposo)
    g = GEOMETRIA
    assert p.x == pytest.approx(g.antebrazo + g.pinza_adelante)
    assert p.y == pytest.approx(g.pinza_lado)
    assert p.z == pytest.approx(g.alto_hombro + g.brazo - g.pinza_abajo)


def test_la_base_gira_sin_cambiar_altura_ni_distancia(config):
    home = {a: config.articulaciones[a].home for a in ARTICULACIONES_BRAZO}
    a = directa({**home, "BASE": GEOMETRIA.base_al_frente})
    b = directa({**home, "BASE": GEOMETRIA.base_al_frente + 60})
    assert b.z == pytest.approx(a.z)
    assert math.hypot(b.x, b.y) == pytest.approx(math.hypot(a.x, a.y))
    assert b.y > 0  # más grados gira hacia la izquierda del robot (como la maqueta 3D)


def test_sentidos_de_giro(config):
    """Cambiar el sentido refleja el ángulo alrededor de la postura de referencia, y la ida y vuelta sigue valiendo."""
    g = GEOMETRIA
    for campo, art, ref in (("sentido_brazo", "BRAZO", g.brazo_vertical), ("sentido_antebrazo", "ANTEBRAZO", g.antebrazo_horizontal)):
        invertida = replace(g, **{campo: -getattr(g, campo)})
        assert directa({**g.reposo, art: ref + 10}, invertida) == pytest.approx(directa({**g.reposo, art: ref - 10}))
        for pose in poses_validas(config, paso=11):
            punto = directa(pose, invertida)
            giro = math.radians(pose["BASE"] - g.base_al_frente)
            if punto.x * math.cos(giro) + punto.y * math.sin(giro) < 5:
                continue  # con el servo invertido la pinza quedaría detrás del eje de la base: no es una pose real
            alfa = invertida.sentido_brazo * (pose["BRAZO"] - g.brazo_vertical) + 90
            beta = invertida.sentido_antebrazo * (pose["ANTEBRAZO"] - g.antebrazo_horizontal)
            if abs(alfa - beta) < 0.5:
                continue  # brazo estirado del todo: justo en el borde del alcance, el redondeo decide
            try:
                sol = inversa(*punto, config, invertida, actual=pose)
            except FueraDeAlcance:
                pytest.fail(f"{pose} se puede mandar y no volvió con {campo} invertido")
            assert sol.pose == pose
    with pytest.raises(ValueError, match="1 o -1"):
        replace(g, sentido_brazo=2)


# ------------------------------------------------------------------ inversa
def test_ida_y_vuelta(config):
    """directa -> inversa devuelve los mismos ángulos, en todas las poses que se pueden mandar."""
    poses = list(poses_validas(config))
    assert len(poses) > 500
    for pose in poses:
        sol = inversa(*directa(pose), config)
        assert sol.pose == pose
        assert sol.error_mm < 1e-6


def test_puntos_alcanzables_quedan_cerca(config):
    """Para puntos entre poses: el error es solo el redondeo al grado entero que acepta el firmware."""
    rng = random.Random(1)
    lim = config.articulaciones
    probados = 0
    while probados < 300:
        pose = {a: rng.uniform(lim[a].min + 1, lim[a].max - 1) for a in ARTICULACIONES_BRAZO}
        if not config.codo.min + 1 <= config.codo.valor(pose["BRAZO"], pose["ANTEBRAZO"]) <= config.codo.max - 1:
            continue
        sol = inversa(*directa(pose), config)
        assert sol.error_mm < 3.5  # medio grado en cada servo, con el brazo estirado
        assert all(isinstance(g, int) for g in sol.pose.values())
        probados += 1


def test_nunca_devuelve_angulos_fuera_de_rango(config):
    """Barrido de una caja que incluye mucho lugar inalcanzable: o hay error claro, o la pose es mandable."""
    rng = random.Random(2)
    lim = config.articulaciones
    alcanzados = 0
    for _ in range(3000):
        x, y, z = rng.uniform(-250, 250), rng.uniform(-250, 250), rng.uniform(-20, 300)
        try:
            sol = inversa(x, y, z, config)
        except FueraDeAlcance as e:
            assert str(e).startswith("No llego a")
            continue
        alcanzados += 1
        for art, grados in sol.pose.items():
            assert lim[art].min <= grados <= lim[art].max
        assert config.codo.permite(sol.pose["BRAZO"], sol.pose["ANTEBRAZO"])
        assert sol.error_mm < 3.5
    assert alcanzados > 100


@pytest.mark.parametrize("punto, motivo", [
    ((400, 0, 100), "demasiado lejos"),
    ((1e200, 0, 100), "demasiado lejos"),         # sin desbordar el cálculo
    ((0, -1e300, 50), "demasiado lejos"),
    ((100, 0, -5), "debajo de la mesa"),
    ((0, 0, 200), "eje de giro de la base"),
    ((-150, 0, 100), "BASE tendría que ir a"),     # detrás del robot: la base no gira tanto
])
def test_fuera_de_alcance(config, punto, motivo):
    with pytest.raises(FueraDeAlcance, match=motivo):
        inversa(*punto, config)


@pytest.mark.parametrize("art", ["BRAZO", "ANTEBRAZO"])
def test_fuera_del_rango_de_una_articulacion(config, art):
    lim, codo = config.articulaciones, config.codo
    pose = {a: lim[a].home for a in ARTICULACIONES_BRAZO}
    # El brazo por arriba de su máximo y el antebrazo por debajo de su mínimo: con el codo como suma, son los lados
    # donde el otro servo todavía puede dejar el codo dentro de su rango.
    pose[art] = lim[art].max + 8 if art == "BRAZO" else lim[art].min - 8
    otro = "ANTEBRAZO" if art == "BRAZO" else "BRAZO"
    # El otro servo deja el codo dentro de su rango y la pinza sobre la mesa (si no, el aviso sería otro).
    medio = (codo.min + codo.max) // 2
    pose[otro] = max(lim[otro].min, min(lim[otro].max, medio - pose[art]))
    assert codo.permite(pose["BRAZO"], pose["ANTEBRAZO"]) and directa(pose).z > 10
    with pytest.raises(FueraDeAlcance, match=f"{art} tendría que ir a {pose[art]}° y su rango es {lim[art].min}\\.\\.{lim[art].max}"):
        inversa(*directa(pose), config)


def test_el_aviso_describe_la_manera_de_llegar_mas_cercana_al_codo(config):
    """Con el brazo muy plegado hay dos maneras imposibles de llegar; el aviso habla de la que respeta la
    forma del codo (la otra lo dobla al revés y nunca vale), aunque tenga más problemas."""
    lim, codo = config.articulaciones, config.codo
    brazo = lim["BRAZO"].min - 1
    pose = {"BASE": lim["BASE"].home, "BRAZO": brazo, "ANTEBRAZO": codo.min - 29 - brazo}
    with pytest.raises(FueraDeAlcance) as error:
        inversa(*directa(pose), config)
    aviso = str(error.value)
    assert f"BRAZO tendría que ir a {pose['BRAZO']}°" in aviso
    assert f"quedaría en {codo.valor(pose['BRAZO'], pose['ANTEBRAZO']):g} " in aviso


def test_fuera_de_alcance_es_un_valueerror():
    # Así la web lo contesta como 400 (datos inválidos) sin código aparte.
    assert issubclass(FueraDeAlcance, ValueError)


@pytest.mark.parametrize("exceso", [8, -5])
def test_limite_del_codo(config, exceso):
    """Poses dentro del rango de cada servo pero que chocan en el codo (por arriba y por abajo)."""
    pose = pose_que_choca(config, exceso)
    assert not config.codo.permite(pose["BRAZO"], pose["ANTEBRAZO"])
    punto = directa(pose)
    with pytest.raises(FueraDeAlcance, match="límite del codo"):
        inversa(*punto, config)
    # El mismo punto sí se alcanza si el codo permite esa diferencia: el motivo era solo el codo.
    holgado = replace(config, codo=Codo(0, 360))
    assert inversa(*punto, holgado, actual=pose).pose == pose


def test_usa_los_limites_de_la_calibracion(config):
    lim = config.articulaciones
    pose = {a: lim[a].home for a in ARTICULACIONES_BRAZO}
    pose["BASE"] = lim["BASE"].max - 20
    punto = directa(pose)
    assert inversa(*punto, config).pose["BASE"] == pose["BASE"]
    articulaciones = dict(lim)
    articulaciones["BASE"] = replace(lim["BASE"], max=pose["BASE"] - 10)
    with pytest.raises(FueraDeAlcance, match=rf"BASE tendría que ir a {pose['BASE']}° y su rango es {lim['BASE'].min}\.\.{pose['BASE'] - 10}°"):
        inversa(*punto, replace(config, articulaciones=articulaciones))


def test_entradas_raras(config):
    for punto in [(float("nan"), 0, 100), (0, float("inf"), 100), ("a", 0, 100), (None, 0, 100)]:
        with pytest.raises(ValueError, match="X, Y y Z deben ser números"):
            inversa(*punto, config)
    with pytest.raises(ValueError, match="Faltan"):
        directa({"BASE": 90})
    for raro in [float("nan"), float("inf"), "abc", None]:
        with pytest.raises(ValueError, match="El ángulo de BRAZO debe ser un número"):
            directa({**GEOMETRIA.reposo, "BRAZO": raro})


# ------------------------------------------------------------------ medidas: de dónde salen los números
def test_medidas_coinciden_con_las_piezas_stl():
    """Los largos se vuelven a medir en el ensamblaje de las piezas STL (dinamica/datos)."""
    np = pytest.importorskip("numpy")
    from dinamica.modelo import ALFA0, BETA0, puntos_articulacion
    from dinamica.piezas import DATOS, leer_stl, pose_mundo

    p = {k: v * 1000 for k, v in puntos_articulacion().items()}  # mm, x al frente, y a la izquierda, z arriba
    g = GEOMETRIA
    hombro, codo, muneca = p["S"], p["EL"], p["F"]
    # Todas las bisagras giran alrededor de ejes laterales (y): las distancias que cuentan son las del plano x-z.
    # (El antebrazo además va corrido 22 mm hacia un costado respecto del brazo, cosa que no cambia nada.)
    assert np.linalg.norm((codo - hombro)[[0, 2]]) == pytest.approx(g.brazo, abs=0.01)
    assert np.linalg.norm((muneca - codo)[[0, 2]]) == pytest.approx(g.antebrazo, abs=0.01)
    assert math.degrees(math.atan2(codo[2] - hombro[2], codo[0] - hombro[0])) == pytest.approx(math.degrees(ALFA0), abs=0.01)
    assert math.atan2(muneca[2] - codo[2], muneca[0] - codo[0]) == pytest.approx(BETA0, abs=1e-4)
    assert hombro[2] - 35.5 == pytest.approx(g.hombro_sobre_plato, abs=0.01)  # 35,5: pie de la torre 001

    # El punto de agarre, contra los dedos 013 y 014 tal como están en el ensamblaje.
    poses = json.loads((DATOS / "poses_onshape.json").read_text())
    vertices = []
    for clave in ("013", "014"):
        m = pose_mundo(clave, poses)
        v = leer_stl(DATOS / "piezas" / f"eba_{clave}.stl").reshape(-1, 3) / 1000
        vertices.append(((m[:3, :3] @ v.T).T + m[:3, 3]) * 1000)
    dedos = np.vstack(vertices)
    agarre = muneca + np.array([g.pinza_adelante, 0, -g.pinza_abajo])
    assert dedos[:, 0].max() - agarre[0] == pytest.approx(10.4, abs=0.1)              # 10 mm antes de la punta
    assert agarre[2] == pytest.approx((dedos[:, 2].min() + dedos[:, 2].max()) / 2, abs=0.1)  # a media altura
    assert g.pinza_lado == pytest.approx((dedos[:, 1].min() + dedos[:, 1].max()) / 2, abs=0.1)  # entre los dos


def test_igual_al_modelo_del_laboratorio(config):
    """Misma posición que el modelo de cuerpos rígidos de dinamica/ (que arma todas las piezas una por una)."""
    np = pytest.importorskip("numpy")
    from dinamica.modelo import Brazo

    modelo = Brazo()
    g = GEOMETRIA
    origen_sobre_mesa = g.plato_sobre_mesa - 35.5  # el ensamblaje tiene el pie de la torre a 35,5 mm de su origen
    for pose in list(poses_validas(config, paso=23)):
        q = np.radians([
            pose["BASE"] - g.base_al_frente,
            g.sentido_brazo * (pose["BRAZO"] - g.brazo_vertical) + 90,        # alfa del modelo
            g.sentido_antebrazo * (pose["ANTEBRAZO"] - g.antebrazo_horizontal),  # beta del modelo
            0,
        ])
        esperado = modelo.tcp(q) * 1000 + np.array([0, 0, origen_sobre_mesa])
        assert np.allclose(directa(pose), esperado, atol=1e-3), pose


def test_igual_que_la_maqueta_3d():
    """Conversión de ángulos, sentidos de giro y base estimada: los mismos de la maqueta 3D (y su copia plana)."""
    def numero(archivo, patron):
        texto = (RAIZ / "interfaz" / "src" / archivo).read_text(encoding="utf-8")
        m = re.search(patron, texto)
        assert m, f"no encontré {patron!r} en {archivo}"
        return float(m.group(1))

    g = GEOMETRIA
    ts, plano = "tres/brazo.ts", "componentes/VistaPlano.tsx"
    assert numero(ts, r"BASE_AL_FRENTE = (\d+)") == g.base_al_frente
    assert numero(ts, r"BRAZO_VERTICAL = (\d+)") == g.brazo_vertical
    assert numero(ts, r"ANTEBRAZO_HORIZONTAL = (\d+)") == g.antebrazo_horizontal
    assert numero(plano, r"ANTEBRAZO_HORIZONTAL = (\d+)") == g.antebrazo_horizontal
    for archivo in (ts, plano):
        assert numero(archivo, r"SENTIDO_BRAZO = (-?\d+)") == g.sentido_brazo
        assert numero(archivo, r"SENTIDO_ANTEBRAZO = (-?\d+)") == g.sentido_antebrazo
    medida = {c: numero(ts, rf"\b{c}: (\d+(?:\.\d+)?)") for c in ("alto", "platoLuz", "platoAlto", "platoBorde")}
    assert medida["alto"] + medida["platoLuz"] + medida["platoAlto"] - medida["platoBorde"] == g.plato_sobre_mesa
    assert numero(ts, r"PIE_EN_ENSAMBLAJE = (\d+(?:\.\d+)?)") == 35.5


# ------------------------------------------------------------------ CLI
def test_cli_donde_sin_robot(capsys):
    reposo = GEOMETRIA.reposo
    assert main(["donde", *como_argumentos(reposo.values())]) == 0
    assert f"Pinza en {directa(reposo)}" in capsys.readouterr().out
    assert main(["donde", "90", "90"]) == 2


def test_cli_ir_y_donde_con_simulador(capsys, config, brazo):
    pose, punto = objetivo(config)
    assert main(["--sim", "--sim-escala", "100", "ir", *como_argumentos(punto)]) == 0
    salida = capsys.readouterr().out
    assert f": {angulos(pose)}" in salida
    assert f"Posición: {angulos(pose)}" in salida
    # Cada orden suelta arranca un simulador nuevo, en su posición inicial (la misma que este `brazo`).
    inicial = brazo.estado().posiciones
    assert main(["--sim", "--sim-escala", "100", "donde"]) == 0
    assert f"Pinza en {directa(inicial)}" in capsys.readouterr().out


def test_cli_ir_fuera_de_alcance_no_conecta(capsys):
    assert main(["--sim", "ir", "400", "0", "100"]) == 2
    salida = capsys.readouterr()
    assert "demasiado lejos" in salida.err
    assert "Conectado" not in salida.out


def test_cli_numeros_raros_sin_traceback(capsys):
    assert main(["ir", "nan", "0", "100", "--calcular"]) == 2
    assert "X, Y y Z deben ser números" in capsys.readouterr().err
    assert main(["ir", "1e200", "0", "100", "--calcular"]) == 2
    assert "demasiado lejos" in capsys.readouterr().err
    assert main(["donde", "inf", "90", "150"]) == 2
    assert "El ángulo de BASE debe ser un número" in capsys.readouterr().err


def test_cli_ir_calcular_y_robot_real(capsys, monkeypatch, config):
    pose, punto = objetivo(config)
    assert main(["ir", *como_argumentos(punto), "--calcular"]) == 0
    assert angulos(pose) in capsys.readouterr().out

    # Con el robot real pregunta antes de mover (y avisa que los sentidos de giro no están comprobados).
    monkeypatch.setattr(cli, "crear_brazo", lambda *a, **k: pytest.fail("no debía conectar"))

    class Terminal(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr("sys.stdin", Terminal())
    monkeypatch.setattr("builtins.input", lambda _: "n")
    assert main(["ir", *como_argumentos(punto)]) == 1
    salida = capsys.readouterr().out
    assert "todavía no se comprobó" in salida and "BRAZO y ANTEBRAZO" in salida
    assert "No se movió nada" in salida

    # Sin terminal no puede preguntar: no conecta nada.
    monkeypatch.setattr("sys.stdin", io.StringIO())
    assert main(["ir", *como_argumentos(punto)]) == 1
    assert "No se movió nada" in capsys.readouterr().out


def test_consola_donde_e_ir(capsys, monkeypatch, config, brazo):
    pose, punto = objetivo(config)
    inicial = brazo.estado().posiciones
    lineas = iter(["donde", "ir " + " ".join(como_argumentos(punto)), "ir a b c", "ir 400 0 0", "ir nan 0 0", "salir"])
    monkeypatch.setattr("builtins.input", lambda _: next(lineas))
    assert main(["--sim", "--sim-escala", "100", "consola"]) == 0
    salida = capsys.readouterr().out
    assert f"Pinza en {directa(inicial)}" in salida
    assert f"Posición: {angulos(pose)}" in salida
    assert "Uso: ir X Y Z" in salida
    assert "demasiado lejos" in salida
    assert "deben ser números" in salida


# ------------------------------------------------------------------ web
def test_web_cinematica(web, config):  # noqa: F811
    llamar, servicio = web
    pose, punto = objetivo(config)
    reposo = GEOMETRIA.reposo
    estado, r = llamar("/api/cinematica/directa", {"pose": {**reposo, "GRIPPER": 0}})
    assert estado == 200 and r == {k: round(v, 1) for k, v in directa(reposo)._asdict().items()}
    estado, r = llamar("/api/cinematica/inversa", dict(zip("xyz", punto)))
    assert estado == 200 and r["pose"] == pose and r["error_mm"] < 1
    estado, r = llamar("/api/cinematica/inversa", {"x": 400, "y": 0, "z": 100})
    assert estado == 400 and "demasiado lejos" in r["error"]
    estado, r = llamar("/api/cinematica/inversa", {"x": 1e200, "y": 0, "z": 100})
    assert estado == 400 and "demasiado lejos" in r["error"]
    estado, r = llamar("/api/cinematica/inversa", {"x": 150})
    assert estado == 400 and "x, y, z" in r["error"]

    # Mover necesita el robot conectado.
    estado, r = llamar("/api/ir", dict(zip("xyz", punto)))
    assert estado == 400 and "conecta" in r["error"]
    assert llamar("/api/conectar", {"modo": "sim"})[0] == 200
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    estado, r = llamar("/api/ir", {**dict(zip("xyz", punto)), "ms": 0})
    assert estado == 200 and r["pose"] == pose
    servicio.brazo.esperar_quieto()
    assert {a: g for a, g in servicio.brazo.estado().posiciones.items() if a != "GRIPPER"} == pose
    estado, r = llamar("/api/ir", {"x": 0, "y": 0, "z": 400})
    assert estado == 400 and "No llego" in r["error"]


def test_web_valida_numeros_raros(web):  # noqa: F811
    llamar, _ = web
    assert llamar("/api/conectar", {"modo": "sim"})[0] == 200
    llamar("/api/habilitar", {})  # la placa arranca con los servos sueltos
    # json.dumps manda NaN e Infinity tal cual; el servidor los lee como números de Python.
    for raro in [float("nan"), float("inf"), "abc", None]:
        estado, r = llamar("/api/cinematica/directa", {"pose": {**GEOMETRIA.reposo, "BASE": raro}})
        assert estado == 400 and r["error"] == "El ángulo de BASE debe ser un número", raro
    for ruta, cuerpo in [("/api/ir", {"x": 150, "y": 0, "z": 100}), ("/api/mover", {"pose": {"BASE": 100}})]:
        for raro in [float("inf"), 1.5, "abc", True]:
            estado, r = llamar(ruta, {**cuerpo, "ms": raro})
            assert estado == 400 and r["error"] == "ms debe ser un número entero de milisegundos", (ruta, raro)
    assert llamar("/api/velocidad", {"grados_s": float("inf")})[0] == 400  # OverflowError ya no corta la conexión

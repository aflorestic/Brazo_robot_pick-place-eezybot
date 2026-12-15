"""PID del antebrazo: el del firmware del laboratorio (compilado en la PC) y el de `python -m dinamica pid`.

Los tests del firmware corren dos veces: con la rama del UNO (pines directos y ADC de 0 a 1023) y con la del
ESP8266 (PCA9685 y ADS1115 de mentira, lecturas en mV). Los mismos números de sensor sirven en las dos."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("matplotlib")
from dinamica.lab import pid as P  # noqa: E402
from herramientas.lab_en_pc.lab_en_pc import FIRMWARE, LabEnPC, compilador, compilar  # noqa: E402

RAIZ = Path(__file__).parent.parent
CAL = "303 80 703 180"                       # 4 cuentas por grado: ADC 303 = 80°, ADC 703 = 180°
MEJOR = f"PID 1 1 0.02 {CAL}"


def adc(grados: float) -> int:
    return round(303 + (grados - 80) * 4)


@dataclass
class Compilado:
    ruta: Path
    placa: str

    @property
    def maximo(self) -> int:
        """La lectura más alta del sensor: cuentas del ADC del UNO o mV del ADS1115."""
        return 1023 if self.placa == "uno" else 4096

    @property
    def paso(self) -> float:
        """Grados entre dos pulsos posibles: 1 µs en el UNO; en el PCA9685, 4,9 µs (20 ms / 4096)."""
        return 0.1 if self.placa == "uno" else 0.5


@pytest.fixture(scope="module", params=["uno", "esp8266"])
def lib(request, tmp_path_factory):
    if not compilador():
        pytest.skip("hace falta clang++ o g++ para compilar el firmware en la PC")
    return Compilado(compilar(tmp_path_factory.mktemp(f"lab_{request.param}"), placa=request.param), request.param)


class Robot:
    """La placa conectada al antebrazo simulado de `python -m dinamica pid`, que cede 2,4° por el peso.

    `fallo(t_ms)` puede dar otra lectura del potenciómetro y `sensor()` cambia cómo se lee."""

    def __init__(self, lib, sensor=None):
        self.planta = P.Planta(inicio=150.0)
        self.sensor = sensor or (lambda: adc(self.planta.real))
        self.fallo, self._ms, self._visto, self._orden = None, 0, 0, 150.0
        self.placa = LabEnPC(lib.ruta, self.leer)
        self.maximo, self.paso = lib.maximo, lib.paso

    def leer(self, canal, t):
        eventos = self.placa.eventos
        while self._ms < t:                              # pone al día el servo, de a 1 ms
            while self._visto < len(eventos) and eventos[self._visto][0] <= self._ms:
                _, art, que, grados = eventos[self._visto]
                if art == "ANTEBRAZO" and que != "suelto":
                    self._orden = grados
                self._visto += 1
            self.planta.avanzar(self._orden)
            self._ms += 1
        if canal == 0:
            return 512
        v = self.fallo(t) if self.fallo else None
        return self.sensor() if v is None else v

    def orden(self, *a, **k):
        return self.placa.orden(*a, **k)

    def tray(self, desde, hasta, T=1000, **k):
        """TRAY con los 4 servos. Devuelve (respuestas, filas D con números)."""
        r = self.orden(f"TRAY {T} " + " ".join(f"{v:g}" for v in (*desde, *hasta)), **k)
        return r, [[float(x) for x in l[2:].split(",")] for l in r if l.startswith("D,")]


@pytest.fixture
def robot(lib):
    return Robot(lib)


# ---------------------------------------------------------------- apagado por defecto

def test_apagado_por_defecto_no_corrige_ni_mira_el_sensor(lib):
    r = Robot(lib)
    r.fallo = lambda t: 0                    # potenciómetro desconectado: sin PID no importa
    salida, filas = r.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert salida[0] == "INICIO" and salida[-1] == "FIN"
    assert all(len(f) == 7 for f in filas)   # t, 4 referencias, A0 y A1: el formato de siempre
    assert filas[-1][0] == pytest.approx(1500, abs=20)   # 0,5 s después de llegar
    mandado = [g for _, g in r.placa.ordenes("ANTEBRAZO")][-len(filas):]
    assert np.allclose(mandado, [f[3] for f in filas], atol=r.paso)


def test_pid_off_vuelve_a_lo_de_siempre(robot):
    assert robot.orden(MEJOR) == ["OK"]
    assert robot.orden("PID OFF") == ["OK"]
    _, filas = robot.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert all(len(f) == 7 for f in filas)
    assert robot.orden("MOVE 90 150 60 0") == ["OK"]    # antebrazo bajo 80: sin PID se puede (codo 210)


# ---------------------------------------------------------------- corrección y límites

def test_corrige_lo_que_cede(robot):
    _, filas = robot.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert 150 - robot.planta.real > 2                   # sin PID se queda corto
    assert robot.orden(MEJOR) == ["OK"]
    _, filas = robot.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert all(len(f) == 8 for f in filas)               # la última columna es la orden corregida
    assert filas[-1][0] == pytest.approx(4000, abs=20)   # sigue corrigiendo 3 s
    assert filas[-1][3] == 150                           # la referencia no cambia...
    assert filas[-1][7] > 151.5                          # ...la orden compensa lo que cede...
    assert robot.planta.real == pytest.approx(150, abs=0.4)   # ...y el antebrazo llega


@pytest.mark.parametrize("signo", [1, -1])
def test_la_correccion_no_pasa_de_15_grados(robot, signo):
    assert robot.orden(f"PID 5 5 0.1 {CAL}") == ["OK"]
    robot.fallo = lambda t: adc(130 - 18 * signo)        # siempre 18° lejos: pide mucho más de 15°
    _, filas = robot.tray((90, 100, 130, 0), (90, 100, 130, 0))
    correcciones = [(f[7] - f[3]) * signo for f in filas]
    assert len(filas) > 100
    assert max(correcciones) == pytest.approx(15, abs=0.01)
    assert min(correcciones) > 0


def test_la_integral_tiene_tope(robot):
    assert robot.orden(f"PID 0 1 0 {CAL}") == ["OK"]
    robot.fallo = lambda t: adc(120)                     # trabado 10° abajo: sin tope llegaría a 15°
    _, filas = robot.tray((90, 90, 130, 0), (90, 90, 130, 0))
    assert max(f[7] for f in filas) == pytest.approx(135, abs=0.01)


def _ordenes_pid(robot, desde, hasta, lejos):
    """Filas D con el antebrazo quieto y el sensor siempre `lejos` grados por debajo de la referencia."""
    assert robot.orden(f"PID 5 5 0 {CAL}") == ["OK"]
    robot.fallo = lambda t: adc(desde[2] - lejos)
    _, filas = robot.tray(desde, hasta)
    assert filas, "TRAY no se ejecutó"
    return filas


def test_respeta_el_limite_del_antebrazo(robot):
    filas = _ordenes_pid(robot, (90, 90, 175, 0), (90, 90, 175, 0), 15)
    assert max(f[7] for f in filas) == pytest.approx(180, abs=0.01)
    assert max(g for _, g in robot.placa.ordenes("ANTEBRAZO")) < 180 + robot.paso


def test_respeta_el_limite_inferior_del_antebrazo(robot):
    filas = _ordenes_pid(robot, (90, 140, 115, 0), (90, 140, 115, 0), -15)
    assert min(f[7] for f in filas) == pytest.approx(P.ANT_MIN, abs=0.01)


def test_respeta_el_codo_cerrado(robot):
    # el brazo baja de 95 a 92 con el antebrazo en 120: la suma baja a 212 y el PID querría 15° menos
    filas = _ordenes_pid(robot, (90, 95, 120, 0), (90, 92, 120, 0), -15)
    assert min(f[7] + f[2] for f in filas) == pytest.approx(210, abs=0.02)
    assert all(f[7] >= max(P.ANT_MIN, 210 - f[2]) - 0.02 for f in filas)


def test_respeta_el_codo_abierto(robot):
    filas = _ordenes_pid(robot, (90, 145, 175, 0), (90, 150, 175, 0), 15)
    assert max(f[7] + f[2] for f in filas) == pytest.approx(327, abs=0.02)


@pytest.mark.parametrize("destino, error", [
    ("90 90 75 0", "ERR LIMIT 3 110 180"), ("90 90 185 0", "ERR LIMIT 3 30 180"),
    ("90 90 115 0", "ERR LIMIT CODO 210 327"), ("90 150 180 0", "ERR LIMIT CODO 210 327"),
])
def test_con_pid_rechaza_destinos_fuera_de_limites_sin_moverse(robot, destino, error):
    assert robot.orden(MEJOR) == ["OK"]
    antes = len(robot.placa.eventos)
    assert robot.orden(f"MOVE {destino}") == [error]
    assert robot.orden(f"TRAY 1000 90 90 150 0 {destino}") == [error]
    assert robot.orden(f"TRAY 1000 {destino} 90 90 150 0") == [error]
    assert len(robot.placa.eventos) == antes


# ---------------------------------------------------------------- límite del codo, también sin el PID

@pytest.mark.parametrize("destino", ["90 90 115 0", "90 150 180 0", "90 30 150 0", "90 30 30 0", "0 30 80 60"])
def test_sin_pid_rechaza_el_codo_sin_moverse(robot, destino):
    antes = len(robot.placa.eventos)
    assert robot.orden(f"MOVE {destino}") == ["ERR LIMIT CODO 210 327"]
    assert robot.orden(f"TRAY 1000 90 90 150 0 {destino}") == ["ERR LIMIT CODO 210 327"]
    assert robot.orden(f"TRAY 1000 {destino} 90 90 150 0") == ["ERR LIMIT CODO 210 327"]
    assert len(robot.placa.eventos) == antes


@pytest.mark.parametrize("destino", ["90 90 120 0", "90 147 180 0", "90 30 180 0"])
def test_sin_pid_el_codo_justo_en_el_limite_se_acepta(robot, destino):
    assert robot.orden(f"MOVE {destino}") == ["OK"]


def test_en_el_camino_tampoco_sale_del_codo(robot):
    """Entre dos posiciones permitidas, cada orden intermedia también respeta el codo."""
    assert robot.orden("MOVE 90 30 180 0") == ["OK"]                # codo 210 (la suma)
    assert robot.tray((90, 30, 180, 0), (90, 140, 100, 0), T=1000)[0][-1] == "FIN"  # a codo 240, rápido
    assert robot.orden("MOVE 90 147 180 0") == ["OK"]               # codo 327
    brazo, codos = None, []
    for _, art, que, grados in robot.placa.eventos:
        if que != "suelto" and art == "BRAZO":
            brazo = grados
        elif que != "suelto" and art == "ANTEBRAZO" and brazo is not None:
            codos.append(grados + brazo)                             # el antebrazo se escribe después del brazo
    assert len(codos) > 300
    # los grados se reconstruyen de los pulsos: en el UNO cada µs vale 0,095°; en el PCA9685, cada paso 0,46°
    assert 210 - robot.paso <= min(codos) and max(codos) <= 327 + robot.paso


# ---------------------------------------------------------------- lectura imposible

@pytest.mark.parametrize("lectura", [0, "maximo", adc(55), adc(205), adc(150)], ids=["cortado", "en corto", "muy bajo", "muy alto", "salto"])
def test_lectura_imposible_suelta_los_servos(robot, lectura):
    lectura = robot.maximo if lectura == "maximo" else lectura
    assert robot.orden(MEJOR) == ["OK"]
    robot.orden("MOVE 90 90 120 0")
    falla_en = robot.placa.ahora_ms + 1300               # 1 s de espera y 0,3 s de movimiento
    robot.fallo = lambda t: lectura if t > falla_en else None
    salida, filas = robot.tray((90, 90, 120, 0), (90, 90, 140, 0))
    assert salida[-1] == f"ERR SENSOR {lectura}"
    assert 5 < len(filas) < 25                           # empezó a moverse y no llegó
    assert not robot.placa.sujetos                       # los cuatro sueltos
    ultimo = max(t for t, _, que, _ in robot.placa.eventos if que == "pulso")
    assert ultimo <= falla_en + 1                  # ni un pulso más después de la lectura mala


@pytest.mark.parametrize("ref, por_ciclo, limite", [(175, 1, 200), (150, -1, 110)], ids=["fuera del recorrido", "lejos de lo pedido"])
def test_sensor_que_se_va_de_a_poco_suelta(robot, ref, por_ciclo, limite):
    """Sin saltos: la lectura se aleja 1° por ciclo, como un potenciómetro que patina."""
    assert robot.orden(MEJOR) == ["OK"]
    robot.orden(f"MOVE 90 90 {ref} 0")
    desde = robot.placa.ahora_ms + 1000
    robot.fallo = lambda t: adc(ref + por_ciclo * max(0.0, t - desde) / 20)
    salida, filas = robot.tray((90, 90, ref, 0), (90, 90, ref, 0), T=3000)
    assert salida[-1].startswith("ERR SENSOR") and not robot.placa.sujetos
    assert int(salida[-1].split()[-1]) == pytest.approx(adc(limite), abs=8)


def test_cable_cortado_aunque_parezca_un_angulo_posible(robot):
    """Con una calibración donde ADC 0 es 110°, un cable cortado parecería un ángulo normal."""
    robot.sensor = lambda: round((robot.planta.real - 110) * 10)
    robot.orden("MOVE 90 140 115 0")
    assert robot.orden("PID 1 1 0 0 110 700 180") == ["OK"]
    corte = robot.placa.ahora_ms + 1300
    robot.fallo = lambda t: 0 if t > corte else None
    salida, filas = robot.tray((90, 140, 115, 0), (90, 140, 115, 0))
    assert salida[-1] == "ERR SENSOR 0" and filas and not robot.placa.sujetos


def test_si_al_empezar_el_sensor_no_coincide_suelta(robot):
    assert robot.orden(MEJOR) == ["OK"]
    robot.orden("MOVE 90 90 120 0")
    robot.fallo = lambda t: adc(145)                     # creíble, pero el brazo está quieto en 120°
    salida, filas = robot.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert salida[-1].startswith("ERR SENSOR") and not filas
    assert not robot.placa.sujetos


def test_no_se_enciende_con_el_sensor_desconectado(robot):
    robot.fallo = lambda t: robot.maximo
    assert robot.orden(MEJOR) == [f"ERR SENSOR {robot.maximo}"]
    robot.fallo = None
    _, filas = robot.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert all(len(f) == 7 for f in filas)               # siguió apagado


# ---------------------------------------------------------------- parada

@pytest.mark.parametrize("en_ms", [500, 1400, 4000], ids=["esperando", "moviéndose", "corrigiendo al final"])
@pytest.mark.parametrize("texto", ["x", "STOP\n"])
def test_cualquier_byte_detiene_con_el_pid_encendido(robot, en_ms, texto):
    assert robot.orden(MEJOR) == ["OK"]
    robot.orden("MOVE 90 90 120 0")
    llega = robot.placa.ahora_ms + en_ms
    salida, _ = robot.tray((90, 90, 120, 0), (90, 90, 150, 0), interrumpir_en_ms=en_ms, con=texto)
    assert salida[-1] == "STOP" and "FIN" not in salida
    assert not robot.placa.sujetos
    sueltos = [t for t, _, que, _ in robot.placa.eventos if que == "suelto"]
    assert len(sueltos) == 4 and max(sueltos) - llega <= 22     # dentro del mismo ciclo de 20 ms
    assert max(t for t, _, que, _ in robot.placa.eventos if que == "pulso") <= min(sueltos)


def test_stop_y_enable_con_el_pid_encendido(robot):
    assert robot.orden(MEJOR) == ["OK"]
    assert robot.orden("STOP") == ["OK"]
    assert not robot.placa.sujetos
    assert robot.orden("ENABLE") == ["OK"]
    assert len(robot.placa.sujetos) == 4


# ---------------------------------------------------------------- comando PID

@pytest.mark.parametrize("texto, error", [
    ("PID 1 1 0,02 303 80 703 180", "ERR ARGS"),         # con coma decimal no se lee como 0
    ("PID 1 1 0.02", "ERR ARGS"), ("PID 1 1 0.02 303 80 703 180 5", "ERR ARGS"), ("PID ON", "ERR ARGS"),
    ("PID -1 1 0 303 80 703 180", "ERR PID"), ("PID 9 1 0 303 80 703 180", "ERR PID"),
    ("PID 1 1 0.5 303 80 703 180", "ERR PID"), ("PID 1 1 0 303 80 310 180", "ERR PID"),
    ("PID 1 1 0 303 80 703 85", "ERR PID"), ("PID 1 1 0 303 80 5000 180", "ERR PID"),
])
def test_comando_pid_invalido_no_lo_enciende(robot, texto, error):
    assert robot.orden(texto) == [error]
    _, filas = robot.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert all(len(f) == 7 for f in filas)


def test_potenciometro_al_reves(lib):
    """Si el ADC baja cuando el antebrazo sube, los dos puntos de calibración lo arreglan."""
    r = Robot(lib)
    r.sensor = lambda: 1023 - adc(r.planta.real)          # mismos números en las dos placas
    assert r.orden("PID 1 1 0.02 720 80 320 180") == ["OK"]
    r.tray((90, 90, 120, 0), (90, 90, 150, 0))
    assert r.planta.real == pytest.approx(150, abs=0.4)


# ---------------------------------------------------------------- firmware, Python y configuración dicen lo mismo

def test_mismos_numeros_en_firmware_python_y_calibracion():
    fuente = FIRMWARE.read_text(encoding="utf-8")

    def del_firmware(nombre):
        return float(re.search(rf"\b{nombre} = ([\d.]+)", fuente).group(1))

    for nombre, valor in {
        "PID_CORRECCION_MAX": P.CORRECCION_MAX, "PID_INTEGRAL_MAX": P.INTEGRAL_MAX, "PID_FILTRO_D": P.FILTRO_D,
        "PID_ANT_MIN": P.ANT_MIN, "PID_ANT_MAX": P.ANT_MAX, "CODO_MIN": P.CODO_MIN, "CODO_MAX": P.CODO_MAX,
        "PID_COLA_MS": P.COLA_S * 1000, "TICK_MS": P.TICK_S * 1000,
    }.items():
        assert del_firmware(nombre) == valor, nombre
    assert P.CORRECCION_MAX == 15
    c = json.loads((RAIZ / "config" / "calibracion.json").read_text(encoding="utf-8"))
    ant = c["articulaciones"]["ANTEBRAZO"]
    assert (ant["min"], ant["max"]) == (P.ANT_MIN, P.ANT_MAX), "cambió la calibración: actualiza el firmware y pid.py"
    assert (c["codo"]["min"], c["codo"]["max"]) == (P.CODO_MIN, P.CODO_MAX), "cambió el codo: actualiza el firmware y pid.py"


@pytest.mark.parametrize("ganancias", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 0.02)])
def test_el_firmware_hace_lo_mismo_que_la_simulacion(lib, ganancias):
    """El .ino real, conectado al mismo servo simulado, da la curva que muestra `python -m dinamica pid`."""
    r = Robot(lib)
    r.sensor = r.planta.adc                              # el potenciómetro no lineal de la simulación
    assert r.orden(P.linea_firmware(ganancias, r.planta.puntos)) == ["OK"]
    salida = r.orden("TRAY 1500 90 90 120 0 90 90 150 0")
    assert salida[-1] == "FIN"
    d = np.array([[float(x) for x in l[2:].split(",")] for l in salida if l.startswith("D,")])
    sim = P.simular(ganancias, subida_s=1.5, semilla=None)
    n = min(len(d), len(sim["t"]))
    assert n > 220
    # La simulación manda pulsos exactos; el PCA9685 los redondea a pasos de 0,46°, así que en el ESP8266 las
    # órdenes se apartan más (hasta 0,9° con Kd). Lo que importa es igual en las dos: dónde termina el antebrazo.
    uno = lib.placa == "uno"
    assert np.abs(d[:n, 7] - sim["orden"][:n]).max() < (0.6 if uno else 1.2)
    assert np.abs(d[-50:, 7].mean() - sim["orden"][-50:].mean()) < (0.15 if uno else 1.0)
    assert r.planta.real == pytest.approx(sim["real"][-1], abs=0.3)


# ---------------------------------------------------------------- ajuste simulado

def test_pid_de_python_respeta_los_limites():
    for brazo in (30, 60, 90, 120, 150):
        for ref in range(int(P.ANT_MIN), 181, 10):
            for lejos in (-30, 30):
                pid = P.Pid(5, 5, 0.1)
                for _ in range(100):
                    o = pid.orden(ref, ref + lejos, brazo)
                assert max(P.ANT_MIN, 210 - brazo) <= o <= min(180, 327 - brazo)
                if max(P.ANT_MIN, 210 - brazo) <= ref <= min(180, 327 - brazo):
                    assert abs(o - ref) <= 15


def test_resultados_del_ajuste(monkeypatch):
    monkeypatch.setattr(P, "REPETICIONES", 3)
    filas = {f["ganancias"]: f for f in P.comparar()}
    assert filas[(0, 0, 0)]["error"] == pytest.approx(2.4, abs=0.1)
    assert filas[(4, 0, 0)]["oscila"] and 8 < filas[(4, 0, 0)]["vaiven"] < 11
    assert not any(f["oscila"] for g, f in filas.items() if g != (4, 0, 0))
    assert [f["ganancias"] for f in P.mejores(list(filas.values()))] == [(1, 1, 0.02)]
    # La oscilación viene del retraso supuesto del servo: sin él, Kp = 4 no oscila
    sin_retraso = P.comparar([(4, 0, 0)], retraso_ms=0)[0]
    assert not sin_retraso["oscila"]


def test_comando_deja_tabla_y_grafica(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(P, "REPETICIONES", 1)
    monkeypatch.setattr(P, "carpeta", lambda nombre: tmp_path)
    # Con el potenciómetro ya calibrado, además muestra la orden para el Arduino (en grados de servo)
    monkeypatch.setattr(P, "cargar_calibracion", lambda: {
        "servo_a_articulacion": {"ANTEBRAZO": {"signo": 1, "servo_en_cero": 155}},
        "potenciometros": {"B": {"q_min": -60, "q_max": 20, "adc_min": 345.3, "adc_max": 672.8}}})
    monkeypatch.setattr("sys.argv", ["dinamica pid", "--duracion", "0.5"])
    P.main()
    tabla = (tmp_path / "tabla_pid_T0.5s.csv").read_text(encoding="utf-8").splitlines()
    assert len(tabla) == 1 + len(P.INTENTOS) and all(l.endswith("simulado") for l in tabla[1:])
    assert (tmp_path / "pid_comparacion_T0.5s.png").stat().st_size > 10_000
    texto = capsys.readouterr().out
    assert "SIMULADO" in texto
    assert re.search(r"PID [\d.]+ [\d.]+ [\d.]+ 345 95 673 175\n", texto)

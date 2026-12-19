"""PID externo de BASE, BRAZO y ANTEBRAZO: calibración de los sensores, ganancias, ensayos e indicadores.

El PID corre en el firmware (0.3 o más nuevo, con el ADS1115): cada 20 ms compara la referencia con el ángulo que
mide el potenciómetro y corrige la orden que recibe el servo. Aquí está lo que hace la computadora:

- config/pid.json guarda, por articulación, la calibración del sensor (dos puntos: mV y ángulo real), las ganancias
  y la tolerancia. Al conectar se le manda la calibración a la placa (CAL); el PID siempre arranca apagado.
- ensayo(): el mismo escalón sin PID externo y con PID externo, muestreado con PIDSTAT, para comparar.
- metricas(): MAE, RMSE, error máximo, error final, tiempo de subida, de establecimiento y sobreimpulso.
- barrido(): mueve una articulación de a pasos, mide el voltaje en cada ángulo y ajusta la recta mV = a + b·grados
  (recta_barrido), para calibrar el sensor sin anotar los puntos a mano.

Las ganancias que trae pid.json son un punto de partida (las que funcionaron en la simulación del antebrazo), no
valores ajustados en el robot.
"""
from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from .protocolo import SENSORES, ErrorRobot, es_ready, normalizar_articulacion

RAIZ = Path(__file__).resolve().parent.parent
RUTA_POR_DEFECTO = RAIZ / "config" / "pid.json"
VERSION_MINIMA = (0, 3)

# Límites de las ganancias. El firmware acepta Kd hasta 0,5, pero con 0,3 o más la orden ya salta de un tope al
# otro (el servo traquetea): aquí se deja en 0,2.
KP_MAX, KI_MAX, KD_MAX = 5.0, 5.0, 0.2
TOLERANCIA_MAX = 20.0
# Ganancias de partida (sin probar en el robot): en el modelo del servo con su retraso, Kp 0,5 y Ki 1,5 quitan el
# error fijo sin pasarse; Kp 1,5 o más hace oscilar a un MG90S. Kd no ayuda y hace zumbar al servo.
GANANCIAS_DE_PARTIDA = {"kp": 0.5, "ki": 1.5, "kd": 0.0, "tolerancia": 2.0}
# Pendiente de cada sensor medida en el robot el 9 dic 2026 (mV/°), para avisar si una calibración no se le parece.
PENDIENTE_ESPERADA = {"BASE": 10.2, "BRAZO": -13.9, "ANTEBRAZO": 15.9}
# Grados que puede haber entre lo medido y la referencia con la articulación quieta y el PID apagado: el servo se
# queda corto 3 a 4°. Más es una calibración que no corresponde (cables cambiados, otro firmware).
DIFERENCIA_CAL_MAX = 10.0

MODOS = ("SIN_PID_EXTERNO", "CON_PID_EXTERNO")
COLUMNAS_CSV = ("tiempo_ms", "articulacion", "modo", "referencia_deg", "angulo_real_deg", "error_deg", "voltaje_V",
                "orden_servo_deg", "Kp", "Ki", "Kd")


# ---------------------------------------------------------------------------------------------- calibración
@dataclass
class Calibracion:
    """Dos puntos del sensor: (mV, ángulo real) en la escala de los servos (la misma de los diales)."""
    mv1: int
    g1: int
    mv2: int
    g2: int

    def __post_init__(self):
        for mv in (self.mv1, self.mv2):
            if not 0 <= mv <= 4096:
                raise ValueError("El voltaje debe estar entre 0 y 4096 mV")
        for g in (self.g1, self.g2):
            if not 0 <= g <= 180:
                raise ValueError("El ángulo debe estar entre 0 y 180°")
        if abs(self.mv2 - self.mv1) < 100:
            raise ValueError("Los dos puntos tienen casi el mismo voltaje: aléjalos más (al menos 100 mV)")
        if abs(self.g2 - self.g1) < 10:
            raise ValueError("Los dos puntos tienen que estar al menos a 10° uno del otro")

    @property
    def mv_por_grado(self) -> float:
        return (self.mv2 - self.mv1) / (self.g2 - self.g1)

    def grados(self, mv: float) -> float:
        return self.g1 + (mv - self.mv1) / self.mv_por_grado

    def mv(self, grados: float) -> float:
        return self.mv1 + (grados - self.g1) * self.mv_por_grado

    def corregida(self, mv_ahora: float, grados_reales: float) -> "Calibracion":
        """La misma recta corrida para que 'mv_ahora' dé 'grados_reales' (el ángulo medido con transportador).

        Mueve los mV de los dos puntos y deja la pendiente: corrige el error fijo del servo que el barrido no ve.
        """
        if not 0 <= grados_reales <= 180:
            raise ValueError("El ángulo debe estar entre 0 y 180°")
        delta = mv_ahora - self.mv(grados_reales)
        mv1, mv2 = int(round(self.mv1 + delta)), int(round(self.mv2 + delta))
        if not (0 <= mv1 <= 4096 and 0 <= mv2 <= 4096):
            raise ValueError("Con ese ángulo la calibración se sale de 0 a 4096 mV: revisa la medida")
        return Calibracion(mv1, self.g1, mv2, self.g2)

    def orden(self, articulacion: str) -> str:
        return f"CAL {articulacion} {self.mv1} {self.g1} {self.mv2} {self.g2}"

    def lista(self) -> list[int]:
        return [self.mv1, self.g1, self.mv2, self.g2]


@dataclass
class AjusteArticulacion:
    cal: Calibracion | None = None
    kp: float = GANANCIAS_DE_PARTIDA["kp"]
    ki: float = GANANCIAS_DE_PARTIDA["ki"]
    kd: float = GANANCIAS_DE_PARTIDA["kd"]
    tolerancia: float = GANANCIAS_DE_PARTIDA["tolerancia"]

    def json(self) -> dict:
        return {"cal": self.cal.lista() if self.cal else None, "kp": self.kp, "ki": self.ki, "kd": self.kd,
                "tolerancia": self.tolerancia}


@dataclass
class AjustePid:
    articulaciones: dict[str, AjusteArticulacion] = field(default_factory=lambda: {a: AjusteArticulacion() for a in SENSORES})
    ruta: Path | None = None

    def json(self) -> dict:
        return {a: aj.json() for a, aj in self.articulaciones.items()}


def validar_ganancias(kp: float, ki: float, kd: float, tolerancia: float | None = None) -> tuple[float, float, float]:
    valores = [float(kp), float(ki), float(kd)] + ([] if tolerancia is None else [float(tolerancia)])
    if not all(math.isfinite(v) for v in valores):
        raise ValueError("Las ganancias tienen que ser números")
    if not (0 <= valores[0] <= KP_MAX and 0 <= valores[1] <= KI_MAX and 0 <= valores[2] <= KD_MAX):
        raise ValueError(f"Kp y Ki van de 0 a {KP_MAX:g}; Kd, de 0 a {KD_MAX:g}")
    if tolerancia is not None and not 0 < valores[3] <= TOLERANCIA_MAX:
        raise ValueError(f"La tolerancia va de más de 0 a {TOLERANCIA_MAX:g}°")
    return valores[0], valores[1], valores[2]


def cargar(ruta: str | Path | None = None) -> AjustePid:
    ruta = Path(ruta) if ruta else RUTA_POR_DEFECTO
    ajuste = AjustePid(ruta=ruta)
    if not ruta.exists():
        return ajuste
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"{ruta} no es JSON válido (línea {e.lineno}): {e.msg}") from None
    for a in SENSORES:
        d = datos.get("articulaciones", {}).get(a) or {}
        cal = d.get("cal")
        aj = AjusteArticulacion(
            cal=Calibracion(*[int(v) for v in cal]) if cal else None,
            kp=float(d.get("kp", GANANCIAS_DE_PARTIDA["kp"])),
            ki=float(d.get("ki", GANANCIAS_DE_PARTIDA["ki"])),
            kd=float(d.get("kd", GANANCIAS_DE_PARTIDA["kd"])),
            tolerancia=float(d.get("tolerancia", GANANCIAS_DE_PARTIDA["tolerancia"])),
        )
        validar_ganancias(aj.kp, aj.ki, aj.kd, aj.tolerancia)
        ajuste.articulaciones[a] = aj
    return ajuste


def guardar(ajuste: AjustePid) -> None:
    ruta = ajuste.ruta or RUTA_POR_DEFECTO
    datos = {
        "_nota": ("PID externo de cada articulación. 'cal': [mV1, ángulo1, mV2, ángulo2] del potenciómetro, con el "
                  "ángulo real en la escala de los diales (BASE 90 al frente, BRAZO 90 vertical, ANTEBRAZO 175 "
                  "horizontal, estimado). Las ganancias de partida no están ajustadas en el robot real."),
        "articulaciones": ajuste.json(),
    }
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporal.replace(ruta)


def firmware_con_pid(info: dict | None) -> bool:
    if not info or info.get("firmware") != "EEZYBOT-FW":
        return False
    try:
        return tuple(int(x) for x in info["version"].split(".")[:2]) >= VERSION_MINIMA
    except (KeyError, ValueError):
        return False


def aplicar(brazo, ajuste: AjustePid) -> None:
    """Manda a la placa la calibración de los sensores. No enciende ningún PID."""
    for a, aj in ajuste.articulaciones.items():
        if aj.cal is not None:
            brazo.comando(aj.cal.orden(a))


# ---------------------------------------------------------------------------------------------- barrido
PASO_BARRIDO_MIN, PASO_BARRIDO_MAX = 2, 45
LECTURAS_POR_PUNTO = 5


def angulos_barrido(desde: int, hasta: int, paso: int) -> list[int]:
    """Los ángulos del barrido, de 'desde' a 'hasta' (incluidos los dos), de a 'paso' grados."""
    desde, hasta, paso = int(desde), int(hasta), int(paso)
    if not PASO_BARRIDO_MIN <= paso <= PASO_BARRIDO_MAX:
        raise ValueError(f"El paso va de {PASO_BARRIDO_MIN} a {PASO_BARRIDO_MAX}°")
    if abs(hasta - desde) < 10:
        raise ValueError("El barrido tiene que cubrir al menos 10°")
    signo = 1 if hasta > desde else -1
    angulos = list(range(desde, hasta, signo * paso))
    angulos.append(hasta)
    if len(angulos) < 3:
        raise ValueError("Con ese paso quedan menos de 3 puntos: achícalo")
    return angulos


def recta_barrido(puntos: list[tuple[float, float]]) -> dict:
    """Mínimos cuadrados de mV contra grados: pendiente (mV/°), ordenada (mV en 0°), R² y el peor residuo en grados."""
    if len(puntos) < 3:
        raise ValueError("Hacen falta al menos 3 puntos con lectura")
    n = len(puntos)
    mx = sum(g for g, _ in puntos) / n
    my = sum(v for _, v in puntos) / n
    sxx = sum((g - mx) ** 2 for g, _ in puntos)
    sxy = sum((g - mx) * (v - my) for g, v in puntos)
    syy = sum((v - my) ** 2 for _, v in puntos)
    if sxx == 0:
        raise ValueError("Todos los puntos tienen el mismo ángulo")
    b = sxy / sxx
    a = my - b * mx
    if abs(b) < 0.5:
        raise ValueError(f"El sensor casi no cambió en el barrido ({b:.2f} mV/°): revisa el cable del potenciómetro "
                         "y el ADS1115 (con SENSORS en la Consola)")
    r2 = 0.0 if syy == 0 else (sxy * sxy) / (sxx * syy)
    residuo = max(abs(v - (a + b * g)) for g, v in puntos) / abs(b)
    return {"mv_por_grado": round(b, 3), "mv_en_0": round(a, 1), "r2": round(r2, 5),
            "residuo_max_grados": round(residuo, 2), "puntos": n}


def calibracion_de_recta(recta: dict, desde: int, hasta: int) -> Calibracion:
    """Los dos puntos (mV, grados) que guarda config/pid.json, sacados de la recta en los extremos del barrido."""
    g1, g2 = sorted((int(desde), int(hasta)))
    mv = lambda g: int(round(recta["mv_en_0"] + recta["mv_por_grado"] * g))  # noqa: E731
    try:
        return Calibracion(mv(g1), g1, mv(g2), g2)
    except ValueError as e:
        raise ValueError(f"El sensor casi no cambió en el barrido ({recta['mv_por_grado']:g} mV/°): revisa el cable "
                         f"del potenciómetro. ({e})") from None


def barrido(brazo, articulacion: str, angulos: list[int], *, asentar_s: float = 0.6, lecturas: int = LECTURAS_POR_PUNTO,
            al_medir=None, debe_parar=None) -> list[dict]:
    """Lleva la articulación a cada ángulo, espera que se quede quieta y promedia varias lecturas del sensor.

    Devuelve [{"grados", "mv", "dispersion"}] (mv None si el sensor no dio lectura). Mueve el robot: quien lo llama
    tiene que haber avisado. Apaga antes el PID de esa articulación, para medir el servo solo. El ángulo es el que se
    le ordenó al servo: si el servo se queda corto, la calibración lo absorbe (ver la ayuda de la página PID).
    """
    reloj = brazo.reloj
    brazo.comando(f"PID {articulacion} OFF")
    puntos = []
    for g in angulos:
        if debe_parar and debe_parar():
            raise Cancelado()
        brazo.comando(f"MOVE {articulacion} {int(g)}")
        if brazo.esperar_quieto().detenido:
            raise ErrorRobot("El brazo se detuvo durante el barrido")
        reloj.dormir(asentar_s)
        valores = []
        for _ in range(lecturas):
            v = (brazo.sensores() or {}).get(articulacion)
            if v is not None:
                valores.append(v)
            reloj.dormir(0.03)
        punto = {"grados": int(g), "mv": round(sum(valores) / len(valores), 1) if valores else None,
                 "dispersion": (max(valores) - min(valores)) if valores else None}
        puntos.append(punto)
        if al_medir:
            al_medir(punto)
    return puntos


def csv_barrido(articulacion: str, puntos: list[dict], recta: dict | None) -> str:
    salida = io.StringIO()
    w = csv.writer(salida)
    w.writerow(("articulacion", "angulo_orden_deg", "voltaje_mV", "dispersion_mV", "voltaje_recta_mV", "residuo_deg"))
    for p in puntos:
        recta_mv = None if recta is None else recta["mv_en_0"] + recta["mv_por_grado"] * p["grados"]
        residuo = "" if recta_mv is None or p["mv"] is None or not recta["mv_por_grado"] else \
            f"{(p['mv'] - recta_mv) / recta['mv_por_grado']:.2f}"
        w.writerow((articulacion, p["grados"], "" if p["mv"] is None else f"{p['mv']:.1f}",
                    "" if p["dispersion"] is None else p["dispersion"],
                    "" if recta_mv is None else f"{recta_mv:.1f}", residuo))
    return salida.getvalue()


# ---------------------------------------------------------------------------------------------- estado
@dataclass(frozen=True)
class EstadoPid:
    encendido: dict[str, bool]
    referencia: dict[str, float]
    medido: dict[str, float | None]
    orden: dict[str, float]

    def json(self) -> dict:
        return {"encendido": self.encendido, "referencia": self.referencia, "medido": self.medido, "orden": self.orden}


def parsear_pidstat(linea: str) -> EstadoPid:
    """'PIDS 100 90.0 90.0 150.0 88.2 NA NA 91.6 90.0 150.0' -> EstadoPid."""
    p = linea.split()
    n = len(SENSORES)
    if len(p) != 2 + 3 * n or p[0] != "PIDS" or len(p[1]) != n or set(p[1]) - {"0", "1"}:
        raise ErrorRobot(f"Respuesta de PIDSTAT inválida: {linea!r}")
    try:
        ref = [float(v) for v in p[2:2 + n]]
        med = [None if v == "NA" else float(v) for v in p[2 + n:2 + 2 * n]]
        orden = [float(v) for v in p[2 + 2 * n:]]
    except ValueError:
        raise ErrorRobot(f"Respuesta de PIDSTAT inválida: {linea!r}") from None
    return EstadoPid(dict(zip(SENSORES, (c == "1" for c in p[1]))), dict(zip(SENSORES, ref)),
                     dict(zip(SENSORES, med)), dict(zip(SENSORES, orden)))


def articulacion_con_sensor(nombre: str) -> str:
    a = normalizar_articulacion(nombre)
    if a not in SENSORES:
        raise ValueError(f"{a} no tiene sensor: el PID externo es para {', '.join(SENSORES)}")
    return a


# ---------------------------------------------------------------------------------------------- indicadores
def metricas(t: list[float], ref: list[float], med: list[float], desde: float, tolerancia: float) -> dict:
    """Indicadores de un escalón que empieza en t = 0 (t en s, ángulos en grados).

    El error es referencia - medido. El tiempo de establecimiento es desde cuándo el error queda siempre dentro de la
    tolerancia (None si nunca), mirado con una mediana de 5 muestras para que un pico suelto del sensor no cuente;
    está "dentro de la tolerancia" si se estableció y quedó así al menos el último medio segundo (antes se miraba el
    promedio, y una oscilación alrededor del destino lo cancelaba). El de subida va del 10 % al 90 % del salto; el
    error final es el promedio del último medio segundo; el sobreimpulso, lo que se pasa del destino, en % del salto.
    """
    if not t:
        raise ValueError("El ensayo no tiene muestras")
    errores = [r - m for r, m in zip(ref, med)]
    absolutos = [abs(e) for e in errores]
    hasta = ref[-1]
    salto = hasta - desde
    sentido = 1 if salto >= 0 else -1
    suave = _mediana_movil(absolutos)
    establecimiento = None
    for k in range(len(t) - 1, -1, -1):
        if suave[k] > tolerancia:
            establecimiento = t[k + 1] if k + 1 < len(t) else None
            break
    else:
        establecimiento = t[0]
    subida = None
    if salto:
        t10 = next((ti for ti, m in zip(t, med) if (m - desde) * sentido >= 0.1 * abs(salto)), None)
        t90 = next((ti for ti, m in zip(t, med) if (m - desde) * sentido >= 0.9 * abs(salto)), None)
        if t10 is not None and t90 is not None:
            subida = t90 - t10
    final = [e for ti, e in zip(t, errores) if ti >= t[-1] - 0.5]
    exceso = max(0.0, max((m - hasta) * sentido for m in med))
    return {
        "mae": sum(absolutos) / len(absolutos),
        "rmse": math.sqrt(sum(e * e for e in errores) / len(errores)),
        "error_max": max(absolutos),
        "error_final": sum(final) / len(final),
        "tiempo_subida_s": subida,
        "tiempo_establecimiento_s": establecimiento,
        "sobreimpulso_pct": exceso / abs(salto) * 100 if salto else 0.0,
        "dentro_tolerancia": establecimiento is not None and establecimiento <= t[-1] - 0.5,
    }


def _mediana_movil(valores: list[float], n: int = 5) -> list[float]:
    m = n // 2
    salida = []
    for k in range(len(valores)):
        ventana = sorted(valores[max(0, k - m):k + m + 1])
        salida.append(ventana[len(ventana) // 2])
    return salida


# ---------------------------------------------------------------------------------------------- ensayo
@dataclass
class Muestra:
    t: float           # s desde el escalón
    ref: float
    med: float | None
    orden: float


class Cancelado(Exception):
    pass


def _sin_eventos_de_sensor(brazo, desde: int) -> None:
    """Si la placa apagó un PID (EVT SENSOR), soltó los servos (EVT WATCHDOG) o se reinició, después del evento número
    'desde'."""
    for _, evento in brazo.eventos[desde:]:
        if es_ready(evento):
            raise ErrorRobot("La placa se reinició durante el ensayo (¿bajó la fuente con el movimiento?): los servos "
                             "quedaron sueltos y el PID apagado. Revisa la fuente y pulsa Reactivar.")
        if evento.startswith("EVT SENSOR"):
            p = evento.split()
            cual = p[2] if len(p) > 2 else "?"
            raise ErrorRobot(f"El sensor de {cual} dio lecturas imposibles durante el ensayo ({evento}): la placa apagó "
                             "su PID y el brazo siguió sin corregir. Lo más probable es la calibración: vuelve a calibrar.")
        if evento.startswith("EVT WATCHDOG"):
            raise ErrorRobot(f"La placa soltó los servos durante el ensayo ({evento}).")


def _muestrear(brazo, articulacion: str, segundos: float, cada_s: float, eventos_desde: int, al_muestrear=None,
               debe_parar=None, con_pid: bool = False) -> list[Muestra]:
    reloj = brazo.reloj   # con el simulador acelerado, el tiempo del robot
    muestras, t0 = [], reloj.ahora()
    while (t := reloj.ahora() - t0) <= segundos:
        if debe_parar and debe_parar():
            raise Cancelado()
        e = parsear_pidstat(brazo.comando("PIDSTAT"))
        _sin_eventos_de_sensor(brazo, eventos_desde)
        if con_pid and not e.encendido[articulacion]:
            raise ErrorRobot(f"La placa apagó el PID de {articulacion} a mitad del ensayo")
        m = Muestra(round(t, 3), e.referencia[articulacion], e.medido[articulacion], e.orden[articulacion])
        muestras.append(m)
        if al_muestrear:
            al_muestrear(m)
        reloj.dormir(cada_s - (reloj.ahora() - t0 - t))
    return muestras


def ensayo(brazo, articulacion: str, desde: int, hasta: int, ajuste: AjusteArticulacion, *, segundos: float = 3.0,
           asentar_s: float = 1.5, cada_s: float = 0.02, al_muestrear=None, debe_parar=None) -> dict:
    """El mismo escalón (desde -> hasta, sin rampa) dos veces: sin PID externo y con PID externo.

    Devuelve {modo: {"muestras": [...], "metricas": {...}}}. Mueve el robot: quien lo llama tiene que haber avisado.
    Al terminar deja el PID de esa articulación apagado.
    """
    if ajuste.cal is None:
        raise ValueError(f"Primero calibra el sensor de {articulacion}")
    kp, ki, kd = validar_ganancias(ajuste.kp, ajuste.ki, ajuste.kd, ajuste.tolerancia)
    resultado = {}
    inicio = len(brazo.eventos)
    try:
        for modo in MODOS:
            brazo.comando(f"PID {articulacion} OFF")
            try:
                brazo.comando(f"MOVE {articulacion} {desde}")
            except ErrorRobot:
                _sin_eventos_de_sensor(brazo, inicio)  # si se soltó por el sensor, decirlo así
                raise
            brazo.esperar_quieto()
            if modo == "CON_PID_EXTERNO":
                brazo.comando(f"PID {articulacion} {kp:g} {ki:g} {kd:g}")
            con_pid = modo == "CON_PID_EXTERNO"
            _muestrear(brazo, articulacion, asentar_s, 0.1, inicio, debe_parar=debe_parar, con_pid=con_pid)  # asentarse
            try:
                brazo.comando(f"MOVE {articulacion} {hasta} 0")
            except ErrorRobot:
                _sin_eventos_de_sensor(brazo, inicio)
                raise
            muestras = _muestrear(brazo, articulacion, segundos, cada_s, inicio,
                                  (lambda m, modo=modo: al_muestrear(modo, m)) if al_muestrear else None, debe_parar,
                                  con_pid)
            validas = [m for m in muestras if m.med is not None]
            if len(validas) < len(muestras) * 0.9:
                raise ErrorRobot("El sensor no dio lectura en muchas muestras: revisa la calibración")
            resultado[modo] = {
                "muestras": [m.__dict__ for m in muestras],
                "metricas": metricas([m.t for m in validas], [m.ref for m in validas], [m.med for m in validas],
                                     desde, ajuste.tolerancia),
            }
    finally:
        try:
            brazo.comando(f"PID {articulacion} OFF")
        except ErrorRobot:
            pass
    return resultado


def csv_ensayo(articulacion: str, resultado: dict, ajuste: AjusteArticulacion) -> str:
    """Las muestras de un ensayo con las columnas del informe (voltaje calculado con la calibración)."""
    salida = io.StringIO()
    w = csv.writer(salida)
    w.writerow(COLUMNAS_CSV)
    for modo, datos in resultado.items():
        ganancias = (ajuste.kp, ajuste.ki, ajuste.kd) if modo == "CON_PID_EXTERNO" else ("", "", "")
        for m in datos["muestras"]:
            med = m["med"]
            fila = [round(m["t"] * 1000), articulacion, modo, f"{m['ref']:.1f}",
                    "" if med is None else f"{med:.1f}", "" if med is None else f"{m['ref'] - med:.1f}",
                    "" if med is None or ajuste.cal is None else f"{ajuste.cal.mv(med) / 1000:.4f}",
                    f"{m['orden']:.1f}", *ganancias]
            w.writerow(fila)
    return salida.getvalue()

"""Ajuste del PID del antebrazo, SIMULADO. No son mediciones ni mueve el robot.

Compara varios juegos de ganancias (Kp, Ki, Kd) subiendo el antebrazo de 120° a 150° de servo con
20 g en la pinza y el brazo quieto en 90°. El control es el mismo del firmware
(firmware/lab_dinamica, comando PID): cada 20 ms

    orden = referencia + Kp error + Ki integral + Kd derivada

con la corrección limitada a ±15° y la orden dentro de los límites del antebrazo y del codo.

De dónde sale lo que se simula:
  - Servo, potenciómetro y ADC: los de simular_sesion3.py (retraso de primer orden de 60 ms, zona muerta de
    ±0,47°, caída por el peso, no linealidad, 10 bits y ruido). El servo se calcula cada 1 ms.
  - Retraso de 20 ms (SUPUESTO que no está en simular_sesion3.py): el servo recibe un pulso cada 20 ms, así que
    tarda hasta 20 ms en enterarse de una orden nueva. Cambia mucho el resultado: pruébalo con --retraso.
  - Calibración del potenciómetro con dos puntos, sin error de transportador.

Uso:  .venv/bin/python -m dinamica pid                   subida de golpe (la prueba más exigente)
      .venv/bin/python -m dinamica pid --duracion 1.5    subida suave en 1,5 s, como la hace TRAY en el firmware
Escribe la tabla y la gráfica en dinamica/resultados/pid_simulado/.
"""
from __future__ import annotations

import argparse
from functools import lru_cache

import numpy as np

from ..comun import COLORES, carpeta, estilo, guardar_csv
from ..modelo import Brazo
from ..piezas import cargar_parametros
from ..trayectoria import quintica
from .comun_lab import cargar_calibracion, q_a_servo, servo_a_q
from .simular_sesion3 import PUNTOS, adc_ideal, paso_servo

# Los mismos números que firmware/lab_dinamica (tests/test_pid.py comprueba que coincidan)
TICK_S = 0.02
CORRECCION_MAX = 15.0            # °
INTEGRAL_MAX = 5.0               # ° s
FILTRO_D = 0.4
ANT_MIN, ANT_MAX = 110.0, 180.0  # ° de servo (config/calibracion.json)
CODO_MIN, CODO_MAX = 210.0, 327.0  # ° de antebrazo + brazo (la suma: los servos del hombro giran opuestos)
COLA_S = 3.0                     # sigue corrigiendo este tiempo después de llegar

INTENTOS = [(0, 0, 0), (4, 0, 0), (1, 0, 0), (1, 1, 0), (1, 1, 0.02)]
INICIO, FINAL, BRAZO_SERVO, CARGA_G = 120.0, 150.0, 90.0, 20.0
RETRASO_MS = 20
REPETICIONES = 10                # mismo ensayo con distinto ruido del ADC
FINAL_S = 1.0                    # el error final y la vibración se miden en el último segundo
OSCILA_DESDE = 1.0               # ° de vaivén: más que la zona muerta completa del servo (0,95°)
EMPATE = 0.25                    # ° que representa una cuenta del ADC: no se distinguen diferencias menores


class Pid:
    """Copia de pidOrden() del firmware."""

    def __init__(self, kp: float, ki: float, kd: float):
        self.kp, self.ki, self.kd = kp, ki, kd
        self.integral = self.derivada = 0.0
        self.antes: float | None = None

    def orden(self, ref: float, medido: float, brazo: float) -> float:
        if self.antes is None:
            self.antes = medido
        error = ref - medido
        self.integral = _limitar(self.integral + error * TICK_S, -INTEGRAL_MAX, INTEGRAL_MAX)
        # derivada de lo medido, cambiada de signo: no da un golpe cuando la referencia salta
        self.derivada += FILTRO_D * ((self.antes - medido) / TICK_S - self.derivada)
        self.antes = medido
        correccion = self.kp * error + self.ki * self.integral + self.kd * self.derivada
        correccion = _limitar(correccion, -CORRECCION_MAX, CORRECCION_MAX)
        return _limitar(ref + correccion, max(ANT_MIN, CODO_MIN - brazo), min(ANT_MAX, CODO_MAX - brazo))


def _limitar(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@lru_cache
def _peso(carga_g: float) -> tuple[np.ndarray, np.ndarray]:
    """Torque por el peso en el servo del antebrazo (N m) para cada ángulo de servo, con el brazo en BRAZO_SERVO."""
    p = cargar_parametros()
    brazo, cal = Brazo(p, carga_kg=carga_g / 1000.0), {"servo_a_articulacion": p["servo_a_articulacion"]}
    alfa, grados = servo_a_q(BRAZO_SERVO, "BRAZO", cal), np.arange(60.0, 201.0)
    return grados, np.array([brazo.G(np.radians([0, alfa, servo_a_q(s, "ANTEBRAZO", cal), 0]))[2] for s in grados])


class Planta:
    """Antebrazo simulado: recibe órdenes de servo y devuelve lo que leería el ADC en A1."""

    def __init__(self, carga_g: float = CARGA_G, retraso_ms: int = RETRASO_MS, inicio: float = INICIO):
        p = cargar_parametros()
        self.cal = {"servo_a_articulacion": p["servo_a_articulacion"]}
        self.tp = p["servo"]["torque_parada_kgfcm"] * 9.80665 / 100.0
        self._peso = _peso(carga_g)
        # Calibración de dos puntos, como la de la Actividad 7: (ADC, grados de servo) en cada extremo
        extremos = [min(PUNTOS["B"]), max(PUNTOS["B"])]
        self.puntos = [(float(adc_ideal("B", q)), float(q_a_servo(q, "ANTEBRAZO", self.cal))) for q in extremos]
        self.cola = [inicio] * int(retraso_ms)
        self.real = inicio
        for _ in range(2000):                       # el peso lo hace ceder antes de empezar
            self.avanzar(inicio)

    def q(self, servo: float) -> float:
        return float(servo_a_q(servo, "ANTEBRAZO", self.cal))

    def avanzar(self, orden: float) -> float:
        """1 ms con esa orden; la obedece `retraso_ms` después."""
        self.cola.append(orden)
        peso = float(np.interp(self.real, *self._peso))
        self.real = paso_servo(self.real, self.cola.pop(0), peso, self.tp, 0.001)
        return self.real

    def adc(self, rng=None) -> int:
        return int(adc_ideal("B", self.q(self.real), rng))

    def medido(self, adc: int) -> float:
        (adc1, ang1), (adc2, ang2) = self.puntos
        return ang1 + (adc - adc1) * (ang2 - ang1) / (adc2 - adc1)


def referencia(t: float, subida_s: float) -> float:
    """De INICIO a FINAL: de golpe si subida_s es 0; si no, con la quíntica del firmware."""
    if subida_s <= 0:
        return FINAL
    return float(quintica([INICIO], [FINAL], subida_s, [t])[0][0, 0])


def simular(ganancias, subida_s: float = 0.0, retraso_ms: int = RETRASO_MS, carga_g: float = CARGA_G,
            semilla: int | None = 0) -> dict[str, np.ndarray]:
    """Un ensayo. El PID empieza en t = 0, junto con la subida (igual que TRAY). semilla=None: sin ruido."""
    planta, pid = Planta(carga_g, retraso_ms), Pid(*ganancias)
    rng = None if semilla is None else np.random.default_rng(semilla)
    filas = []
    for k in range(int(round((subida_s + COLA_S) / TICK_S)) + 1):
        t = k * TICK_S
        ref = referencia(t, subida_s)
        orden = pid.orden(ref, planta.medido(planta.adc(rng)), BRAZO_SERVO)
        filas.append((t, ref, planta.real, orden))
        for _ in range(int(round(TICK_S * 1000))):
            planta.avanzar(orden)
    return dict(zip(("t", "ref", "real", "orden"), np.array(filas).T))


def medir(r: dict) -> tuple[float, float, float]:
    """(error final, cuánto se pasó, vaivén al final), en grados y con el ángulo verdadero del modelo."""
    ultimo = r["real"][r["t"] >= r["t"][-1] - FINAL_S]
    return float(FINAL - ultimo.mean()), float(max(0.0, r["real"].max() - FINAL)), float(np.ptp(ultimo))


def comparar(intentos=INTENTOS, subida_s: float = 0.0, retraso_ms: int = RETRASO_MS) -> list[dict]:
    """Promedio de cada intento sobre varias repeticiones con distinto ruido."""
    filas = []
    for g in intentos:
        ensayos = [simular(g, subida_s, retraso_ms, semilla=s) for s in range(REPETICIONES)]
        error, paso, vaiven = np.mean([medir(r) for r in ensayos], axis=0)
        filas.append({"ganancias": g, "error": float(error), "paso": float(paso), "vaiven": float(vaiven),
                      "oscila": bool(vaiven > OSCILA_DESDE), "ensayo": ensayos[0]})
    return filas


def mejores(filas: list[dict]) -> list[dict]:
    """Los que no oscilan, con menos error final + lo que se pasó. El primero gana; los demás empatan con él."""
    def nota(f):
        return abs(f["error"]) + f["paso"]
    quietos = sorted((f for f in filas if not f["oscila"]), key=nota)
    return [f for f in quietos if nota(f) - nota(quietos[0]) < EMPATE]


def _nombre(g) -> str:
    return "Sin PID" if not any(g) else "Kp {:g}  Ki {:g}  Kd {:g}".format(*g)


def _coma(v: float, decimales: int = 1) -> str:
    return f"{v:.{decimales}f}".replace(".", ",")


def graficar(filas: list[dict], ruta, subida_s: float, retraso_ms: int):
    plt = estilo()
    fig, ejes = plt.subplots(2, len(filas), figsize=(2.7 * len(filas), 6.4), sharex=True, sharey="row",
                             gridspec_kw={"height_ratios": [1, 1.15]}, constrained_layout=True, squeeze=False)
    fig.get_layout_engine().set(h_pad=0.08, hspace=0.04)
    for col, f in enumerate(filas):
        r = f["ensayo"]
        t = np.concatenate([[-0.3, 0.0], r["t"]])   # un poco de antes, quieto en 120° y sin PID
        ref = np.concatenate([[INICIO, INICIO], r["ref"]])
        real = np.concatenate([[r["real"][0]] * 2, r["real"]])
        for eje in ejes[:, col]:
            eje.plot(t, ref, color="#222222", lw=1.2, ls=(0, (4, 2)), label="referencia")
            eje.plot(t, real, color=COLORES[2], lw=2, solid_capstyle="round", label="ángulo simulado")
            eje.text(0.5, 0.06, "SIMULADO", transform=eje.transAxes, ha="center", color="#b5b5b5", fontsize=11, weight="bold")
            eje.grid(alpha=0.3, lw=0.6)
        ejes[0, col].set_title(f"{_nombre(f['ganancias'])}\nerror final {_coma(f['error'])}°, se pasó {_coma(f['paso'])}°\n"
                               + (f"OSCILA {_coma(f['vaiven'])}°" if f["oscila"] else "no oscila"), fontsize=9)
        ejes[1, col].set_xlabel("tiempo (s)")
    ejes[0, 0].set_ylabel("antebrazo (° de servo)")
    ejes[1, 0].set_ylabel("acercamiento cerca de 150° (°)")
    ejes[0, 0].set_ylim(112, 160)
    ejes[1, 0].set_ylim(142, 157)
    ejes[0, 0].set_xlim(-0.3, r["t"][-1])
    subida = "de golpe" if subida_s <= 0 else f"en {_coma(subida_s)} s"
    fig.suptitle(f"SIMULACIÓN, no es una medición del robot. Antebrazo de 120° a 150° {subida}, con {CARGA_G:g} g y "
                 f"{retraso_ms} ms de retraso en el servo", fontsize=11, weight="bold")
    fig.legend(*ejes[0, 0].get_legend_handles_labels(), loc="outside lower center", ncols=2)
    fig.savefig(ruta)
    plt.close(fig)


def puntos_calibracion(cal: dict):
    """Los dos puntos (lectura del sensor, grados de servo) del antebrazo calibrado, o None si falta calibrarlo."""
    if "B" not in cal["potenciometros"]:
        return None
    c = cal["potenciometros"]["B"]
    return [(c[f"adc_{x}"], float(q_a_servo(c[f"q_{x}"], "ANTEBRAZO", cal))) for x in ("min", "max")]


def linea_firmware(ganancias, puntos) -> str:
    """El comando PID para el Arduino, con los dos puntos de calibración (ADC, grados de servo)."""
    (adc1, ang1), (adc2, ang2) = puntos
    return "PID " + " ".join(f"{v:g}" for v in (*ganancias, round(adc1), round(ang1, 1), round(adc2), round(ang2, 1)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--duracion", type=float, default=0.0, help="segundos que tarda la subida (0 = de golpe)")
    ap.add_argument("--retraso", type=int, default=RETRASO_MS, help="retraso supuesto del servo, en ms (por defecto 20)")
    a = ap.parse_args()
    if a.duracion != 0 and not 0.5 <= a.duracion <= 20:
        raise SystemExit("--duracion va de 0.5 a 20 segundos, como en el firmware (o 0 para subir de golpe).")
    if not 0 <= a.retraso <= 200:
        raise SystemExit("--retraso va de 0 a 200 ms.")

    filas = comparar(subida_s=a.duracion, retraso_ms=a.retraso)
    d = carpeta("pid_simulado")
    sufijo = (f"_T{a.duracion:g}s" if a.duracion else "") + (f"_retraso{a.retraso}ms" if a.retraso != RETRASO_MS else "")
    tabla, grafica = d / f"tabla_pid{sufijo}.csv", d / f"pid_comparacion{sufijo}.png"
    guardar_csv(tabla, ["Kp", "Ki", "Kd", "error_final_grados", "se_paso_grados", "vaiven_final_grados", "oscila",
                        "repeticiones", "origen"],
                [[*f["ganancias"], round(f["error"], 2), round(f["paso"], 2), round(f["vaiven"], 2),
                  "si" if f["oscila"] else "no", REPETICIONES, "simulado"] for f in filas])
    graficar(filas, grafica, a.duracion, a.retraso)

    print(f"SIMULADO (no es el robot): antebrazo de 120° a 150° {'en %g s' % a.duracion if a.duracion else 'de golpe'}, "
          f"{CARGA_G:g} g, retraso {a.retraso} ms, promedio de {REPETICIONES} repeticiones")
    print(f"  {'Kp':>4} {'Ki':>4} {'Kd':>5} {'error final':>12} {'se pasó':>9} {'vaivén':>8}  oscila")
    for f in filas:
        kp, ki, kd = f["ganancias"]
        print(f"  {kp:>4g} {ki:>4g} {kd:>5g} {f['error']:>11.2f}° {f['paso']:>8.2f}° {f['vaiven']:>7.2f}°  "
              f"{'SÍ' if f['oscila'] else 'no'}")
    primero, *iguales = mejores(filas)
    print(f"Mejor en la simulación: {_nombre(primero['ganancias'])}" +
          (f" (empata con {', '.join(_nombre(f['ganancias']) for f in iguales)}: la diferencia es menor que lo que "
           f"distingue el potenciómetro, {EMPATE:g}°)" if iguales else ""))
    puntos = puntos_calibracion(cargar_calibracion())
    if puntos:
        kp, ki, kd = primero["ganancias"]
        print(f"Con tu calibración, la orden para la placa sería: {linea_firmware(primero['ganancias'], puntos)}")
        print(f"Para capturar un ensayo con ese PID: .venv/bin/python -m dinamica capturar --duracion 3 --pid {kp:g} {ki:g} {kd:g}")
    print(f"Tabla: {tabla}\nGráfica: {grafica}")


if __name__ == "__main__":
    main()

"""Actividad 8: ejecuta la trayectoria coordinada en el brazo real y guarda el CSV de la guía.

Convierte la trayectoria de parametros.json (grados de articulación) a grados de servo con la
calibración, la manda a la placa (firmware/lab_dinamica) y registra cada tic de 20 ms.

Uso:  .venv/bin/python -m dinamica capturar --duracion 3 --carga 0 [--puerto ...] [--ensayo 1] [--pid KP KI KD]

Con --pid enciende el PID del antebrazo con esas ganancias justo antes del ensayo (empezar por 1 0 0,
después 1 1 0 y al final 1 1 0.02; nunca Kp = 4). Sin --pid lo apaga, por si quedó encendido de antes
(el ESP8266 no siempre se reinicia al abrir el puerto).

Salida en dinamica/resultados/sesion3/ensayos/ (con PID, el nombre termina en _pid<kp>-<ki>-<kd>):
  <nombre>.csv       formato de la guía: tiempo_ms,ref1,ref2,ref3,ref4,medida2,medida3 (grados)
  <nombre>_crudo.csv tiempo_ms, referencias en grados de servo y lecturas del brazo y del antebrazo
                     (cuentas en el UNO, mV en el ESP8266); con PID, además la orden corregida del antebrazo
"""
from __future__ import annotations

import argparse

import numpy as np

from ..comun import carpeta, guardar_csv
from ..piezas import cargar_parametros
from .comun_lab import ARTS, Placa, adc_a_q, cargar_calibracion, q_a_servo, servo_a_q
from .pid import ANT_MAX, ANT_MIN, linea_firmware, puntos_calibracion

KP_OSCILA = 4      # en la simulación, Kp = 4 hace oscilar el antebrazo (python -m dinamica pid)


def preparar_pid(ganancias, cal: dict, antebrazo: tuple[float, float]) -> str:
    """La orden PID para la placa, o SystemExit con el motivo si no se puede usar."""
    kp, ki, kd = ganancias
    if not (0 <= kp <= 5 and 0 <= ki <= 5 and 0 <= kd <= 0.1):
        raise SystemExit("--pid: Kp y Ki van de 0 a 5 y Kd de 0 a 0.1 (con punto decimal: 0.02).")
    if kp >= KP_OSCILA:
        raise SystemExit(f"--pid: con Kp = {kp:g} el antebrazo oscila en la simulación. Empieza por --pid 1 0 0.")
    puntos = puntos_calibracion(cal)
    if not puntos:
        raise SystemExit("--pid: falta calibrar el sensor del antebrazo (B): .venv/bin/python -m dinamica calibrar")
    for s in antebrazo:
        if not ANT_MIN <= s <= ANT_MAX:
            raise SystemExit(f"--pid: con el PID el antebrazo debe quedar entre {ANT_MIN:g} y {ANT_MAX:g} grados de servo "
                             f"y la trayectoria lo lleva a {s:.1f}.")
    return linea_firmware(ganancias, puntos)


def encender_pid(placa, linea: str | None) -> None:
    """Enciende el PID con `linea`, o lo apaga si es None. Corta con el motivo si la placa no lo acepta."""
    if linea is None:
        try:
            placa.orden("PID OFF")
        except RuntimeError:
            pass                         # firmware sin PID (antes de la 1.1): no hay nada que apagar
        return
    try:
        placa.orden(linea)
    except RuntimeError as e:
        respuesta = str(e).split("-> ")[-1]
        motivo = {"ERR SENSOR": "la lectura del sensor del antebrazo no coincide con donde está el servo "
                                "(¿cable suelto, otra entrada o hay que volver a calibrar?)",
                  "ERR PID": "la placa no aceptó las ganancias o los puntos de calibración",
                  "ERR CMD": "el firmware de la placa no tiene PID: sube otra vez firmware/lab_dinamica"}
        explicacion = next((v for k, v in motivo.items() if respuesta.startswith(k)), "")
        raise SystemExit(f"No se encendió el PID ({respuesta}){': ' + explicacion if explicacion else ''}. "
                         "No se movió nada.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puerto")
    ap.add_argument("--duracion", type=float, required=True, help="T en segundos (ej. 3 lenta, 1.5 rápida)")
    ap.add_argument("--carga", type=float, default=0, help="carga útil en gramos (solo para el nombre)")
    ap.add_argument("--ensayo", type=int, default=1)
    ap.add_argument("--pid", nargs=3, type=float, metavar=("KP", "KI", "KD"),
                    help="enciende el PID del antebrazo con esas ganancias (ej. 1 1 0); sin esto, lo apaga")
    ap.add_argument("--si", action="store_true", help="no pedir confirmación")
    a = ap.parse_args()

    p = cargar_parametros()
    cal = cargar_calibracion()
    if not cal["calibrado"]:
        raise SystemExit("Primero calibra los potenciómetros: .venv/bin/python -m dinamica calibrar")
    tr = p["trayectoria"]
    s0 = [float(q_a_servo(tr["q0_grados"][i], ARTS[i], cal)) for i in range(4)]
    sf = [float(q_a_servo(tr["qf_grados"][i], ARTS[i], cal)) for i in range(4)]
    for nombre, s in (("inicio", s0), ("final", sf)):
        for i, art in enumerate(ARTS):
            lo, hi = p["limites_servo_grados"][art]
            if not lo <= s[i] <= hi:
                raise SystemExit(f"{art} en el {nombre}: {s[i]:.1f}° de servo, fuera de [{lo}, {hi}]")
    linea_pid = preparar_pid(a.pid, cal, (s0[2], sf[2])) if a.pid else None

    print("Se va a mover el brazo REAL:")
    for i, art in enumerate(ARTS):
        print(f"  {art:<10} {s0[i]:6.1f} -> {sf[i]:6.1f} grados de servo")
    print(f"  duración {a.duracion:g} s. Para parar: Ctrl+C (envía STOP) o cortar la fuente.")
    if linea_pid:
        kp, ki, kd = a.pid
        print(f"  con el PID del antebrazo: Kp {kp:g}, Ki {ki:g}, Kd {kd:g} (corrige hasta 15° y sigue 3 s después de llegar;"
              " si el sensor falla, suelta los servos y el brazo puede caer)")
    else:
        print("  sin PID")
    if not a.si and input("¿Zona despejada, base fijada y fuente lista? Escribe 'si': ").strip().lower() != "si":
        raise SystemExit("Cancelado.")

    placa = Placa(a.puerto)
    crudo = []
    try:
        encender_pid(placa, linea_pid)
        placa.enviar(f"TRAY {int(a.duracion * 1000)} " + " ".join(f"{v:.2f}" for v in s0 + sf))
        while True:
            l = placa.leer()
            if l is None:
                continue
            if l.startswith("D,"):
                v = l[2:].split(",")
                fila = [int(v[0]), *map(float, v[1:5]), int(v[5]), int(v[6])]
                if linea_pid and len(v) > 7:
                    fila.append(float(v[7]))     # la orden corregida del antebrazo
                crudo.append(fila)
            elif l == "FIN":
                break
            elif l.startswith("ERR") or l == "STOP":
                caida = " La placa soltó los servos: revisa el sensor del antebrazo." if l.startswith("ERR SENSOR") else ""
                raise SystemExit(f"La placa respondió {l}.{caida}")
            elif l == "INICIO":
                print("Ejecutando...")
    except KeyboardInterrupt:
        placa.enviar("STOP")
        print("Parado por el usuario.")
    finally:
        placa.cerrar()

    if not crudo:
        raise SystemExit("No llegaron datos.")
    d = carpeta("sesion3/ensayos")
    nombre = f"T{a.duracion:g}s_carga{a.carga:g}g_ensayo{a.ensayo}"
    if linea_pid:
        nombre += "_pid" + "-".join(f"{g:g}" for g in a.pid)
    guardar_csv(d / f"{nombre}_crudo.csv",
                ["tiempo_ms", "servo1", "servo2", "servo3", "servo4", "adc_A0", "adc_A1"]
                + (["orden_antebrazo"] if linea_pid else []), crudo)
    c = np.array(crudo, float)
    refs = [servo_a_q(c[:, 1 + i], ARTS[i], cal) for i in range(4)]
    med2 = adc_a_q(c[:, 5], "A", cal)
    med3 = adc_a_q(c[:, 6], "B", cal)
    guardar_csv(d / f"{nombre}.csv", ["tiempo_ms", "ref1", "ref2", "ref3", "ref4", "medida2", "medida3"],
                [[int(c[k, 0]), *(float(r[k]) for r in refs), float(med2[k]), float(med3[k])] for k in range(len(c))])
    dt = np.diff(c[:, 0])
    print(f"{len(c)} muestras, periodo medio {dt.mean():.1f} ms (máx {dt.max():.0f} ms). Guardado {d / nombre}.csv")


if __name__ == "__main__":
    main()

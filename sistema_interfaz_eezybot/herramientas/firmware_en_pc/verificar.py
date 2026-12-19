"""Verifica el firmware sin Arduino: lo compila para la computadora y lo compara con el simulador.

    python herramientas/firmware_en_pc/verificar.py            # comparación rápida (~10 s)
    python herramientas/firmware_en_pc/verificar.py --banco    # además, el banco completo en tiempo real (~1 min)

Necesita un compilador de C++ (clang++ o g++). En Mac viene con las Command Line Tools de Xcode;
en Linux, con build-essential. En Windows usa WSL.

Qué comprueba:
  1. Que eezybot_fw.ino compile sin advertencias con -Wall -Wextra.
  2. Que firmware y simulador (eezybot/simulador.py) respondan exactamente igual a ~80 comandos.
  3. Que el modo seguimiento (TRACK) recorra la misma trayectoria en los dos.
  4. La lectura del ADS1115 (SENSORS), con un bus I2C de mentira (Wire.h): que lea las tres entradas, que siga
     midiendo después de STOP y que sin el ADS1115 conteste ERR NOSENSOR.
  5. El PID externo con ese ADS1115 de mentira (cada entrada mide siempre lo mismo): la calibración, la
     corrección proporcional y que suelte los servos si lo medido queda lejos de la referencia.
  6. Con --banco: que las 9 pruebas aprueben contra el firmware real.
Si cambias el firmware y esto falla, cambia también el simulador.
"""
from __future__ import annotations

import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
sys.path.insert(0, str(RAIZ))

from eezybot import Brazo, cargar_config  # noqa: E402
from eezybot.banco import PRUEBAS, Contexto, OperadorAutomatico, ejecutar  # noqa: E402
from eezybot.conexion import Conexion  # noqa: E402
from eezybot.reloj import Reloj  # noqa: E402
from eezybot.simulador import VERSION_FW, FirmwareSimulado  # noqa: E402

CASOS = [
    "PING", "INFO", "STATUS", "MOVE BASE 100", "ENABLE", "STATUS", "HOLA", "MOVE CODO 10", "MOVE BASE diez", "MOVE BASE 10 -5", "MOVE BASE 10 70000",
    "MOVEALL 90 90 150", "MOVEALL 90 90 150 0 0", "MOVEALL 90 20 150 0", "GRIP MEDIO", "GRIP OPEN 0",
    "SPEED 0", "SPEED 361", "SPEED 90", "LIMITS BASE 100 50", "LIMITS BASE 10 170", "LIMITS BASE",
    "LIMITS 3 0 70 5", "LIMITS GRIPPER", "WATCHDOG 50", "WATCHDOG 0", "move 0 45 0", "MOVE BASE 9", "MOVE BASE 171",
    "STATUS", "STOP", "MOVE BASE 90", "HOME", "GRIP CLOSE", "STATUS", "ENABLE", "HOME 0", "STATUS",
    "X" * 70, "PING", "MOVE 4 10", "MOVE -1 10", "LIMITS BRAZO 30 150 200",
    "TRACK 90 90 150", "TRACK 90 90 150 0 5", "TRACK 90 20 150 0", "TRACK 120 100 140 30", "ACCEL 5", "ACCEL 6000",
    "ACCEL 300", "STOP", "TRACK 90 90 150 0", "ENABLE", "TRACK 90 90 150 0",
    # El codo es la suma ANTEBRAZO + BRAZO, entre 210 y 327 (firmware 0.4).
    "LIMITS CODO", "LIMITS CODO 10", "LIMITS CODO 50 20", "LIMITS CODO -1 20", "LIMITS CODO 10 361", "HOME 0",
    "TRACK 90 40 100 0", "MOVEALL 90 40 100 0 0", "MOVE ANTEBRAZO 115 0", "MOVE ANTEBRAZO 120 0", "MOVE BRAZO 30 0",
    "MOVE BRAZO 140 0", "MOVE ANTEBRAZO 180 0", "LIMITS CODO 210 300", "MOVE ANTEBRAZO 170 0", "MOVE ANTEBRAZO 175 0",
    "LIMITS CODO 0 360", "LIMITS ANTEBRAZO 0 180 150", "MOVE ANTEBRAZO 30 0", "LIMITS CODO 210 327", "MOVE ANTEBRAZO 29 0",
    "MOVE ANTEBRAZO 31 0", "MOVE BASE 80 0", "TRACK 80 140 31 0", "TRACK 80 140 30 0", "HOME 0", "MOVE BRAZO 30 0",
    "MOVE ANTEBRAZO 153 0", "LIMITS CODO 250 327", "HOME", "LIMITS CODO 210 327", "STATUS",
    "SENSORS", "SENSORS 1", "CAL BASE", "CAL BASE 1000 90 2000 180", "PID BASE 1 0 0", "PID OFF", "PIDSTAT",
]


def compilar(destino: Path, nombre: str = "fw_en_pc", banderas: tuple[str, ...] = ()) -> Path:
    compilador = shutil.which("clang++") or shutil.which("g++")
    if not compilador:
        sys.exit("No encontré clang++ ni g++. En Mac: xcode-select --install · En Linux: sudo apt install build-essential")
    fuente = destino / "fw.cpp"
    fuente.write_text((RAIZ / "firmware" / "eezybot_fw" / "eezybot_fw.ino").read_text(encoding="utf-8"), encoding="utf-8")
    exe = destino / nombre
    r = subprocess.run(
        [compilador, "-std=c++11", "-Wall", "-Wextra", "-Wno-unused-parameter", *banderas, "-I", str(AQUI), "-include", "Arduino.h",
         str(fuente), str(AQUI / "main.cpp"), "-o", str(exe)],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or r.stderr.strip():
        print(r.stderr)
        sys.exit(f"FALLA: el firmware no compila limpio {' '.join(banderas)}")
    print(f"OK   compila sin advertencias {' '.join(banderas)}".rstrip())
    return exe


class ConexionProceso(Conexion):
    """El firmware compilado como si fuera el puerto serie."""

    def __init__(self, exe: Path):
        self.exe, self.reloj, self.p, self.q = exe, Reloj(), None, queue.Queue()

    def abrir(self):
        self.p = subprocess.Popen([str(self.exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        threading.Thread(target=lambda: [self.q.put(l.rstrip("\n")) for l in self.p.stdout], daemon=True).start()

    def cerrar(self):
        if self.p:
            self.p.kill()
            self.p.wait()

    def escribir_linea(self, linea):
        self.p.stdin.write(linea + "\n")
        self.p.stdin.flush()

    def leer_linea(self, timeout):
        limite = time.monotonic() + max(timeout, 0)
        while True:  # salta la línea vacía que el firmware manda antes del READY
            try:
                linea = self.q.get(timeout=max(limite - time.monotonic(), 0))
            except queue.Empty:
                return None
            if linea:
                return linea

    def descartar_entrada(self):
        while not self.q.empty():
            self.q.get_nowait()

    @property
    def descripcion(self):
        return "firmware compilado en la PC"


def comparar(exe: Path) -> bool:
    c = ConexionProceso(exe)
    c.abrir()
    if c.leer_linea(2) != f"READY EEZYBOT-FW {VERSION_FW}":
        c.cerrar()
        print("FALLA: el firmware no saludó con READY")
        return False
    fw = FirmwareSimulado(sensores=False)  # compilado para la PC sin USAR_ADS1115, como un Arduino sin sensores
    diferencias = 0
    for cmd in CASOS:
        c.escribir_linea(cmd)
        real, sim = c.leer_linea(2), fw.procesar(cmd, 0.0)[-1]
        if real != sim:
            diferencias += 1
            print(f"     {cmd!r}: firmware={real!r} simulador={sim!r}")
    c.cerrar()
    print(f"{'OK  ' if not diferencias else 'FALLA'} {len(CASOS)} comandos comparados, {diferencias} diferencias")

    c = ConexionProceso(exe)
    c.abrir()
    c.leer_linea(2)
    fw = FirmwareSimulado()
    for cmd in ("MOVEALL 90 60 160 0 0", "TRACK 160 90 160 0"):
        c.escribir_linea(cmd)
        c.leer_linea(1)
        fw.procesar(cmd, 0.0)
    t0, peor = time.monotonic(), 0
    for n in range(20):
        time.sleep(0.15)
        if n == 2:  # el brazo baja rápido y el antebrazo recién sube: tiene que esperarlo en el tope del codo (suma 210)
            c.escribir_linea("TRACK 160 30 180 0")
            c.leer_linea(1)
            fw.procesar("TRACK 160 30 180 0", (time.monotonic() - t0) * 1000)
        c.escribir_linea("STATUS")
        real = c.leer_linea(1).split()[1:5]
        sim = fw.procesar("STATUS", (time.monotonic() - t0) * 1000)[-1].split()[1:5]
        peor = max(peor, *(abs(int(a) - int(b)) for a, b in zip(real, sim)))
    c.cerrar()
    print(f"{'OK  ' if peor <= 2 else 'FALLA'} seguimiento: diferencia máxima {peor}° entre firmware y simulador")
    return diferencias == 0 and peor <= 2


def sensores(destino: Path) -> bool:
    """La rama del ADS1115 con el Wire.h de mentira, que mide 1000, 1100 y 1200 mV en A0, A1 y A2.

    BASE va en A0, BRAZO en A1 y ANTEBRAZO en A2 (SENSOR_CANALES), así que SENS da 1000 1100 1200.
    """
    ok = True
    for banderas, esperado in ((("-DUSAR_ADS1115=1",), ["SENS 1000 1100 1200"] * 2),
                               (("-DUSAR_ADS1115=1", "-DSIN_ADS"), ["ERR NOSENSOR"] * 2)):
        exe = compilar(destino, "fw_ads", banderas)
        c = ConexionProceso(exe)
        c.abrir()
        c.leer_linea(2)
        time.sleep(0.05)  # que pase una vuelta por las tres entradas
        respuestas = []
        for cmd in ("SENSORS", "STOP", "SENSORS"):
            c.escribir_linea(cmd)
            respuestas.append(c.leer_linea(1))
        c.cerrar()
        obtenido = [respuestas[0], respuestas[2]]
        bien = obtenido == esperado and respuestas[1] == "OK STOP"
        ok = ok and bien
        print(f"{'OK  ' if bien else 'FALLA'} SENSORS {' '.join(banderas)}: {obtenido[0]!r}, y después de STOP {obtenido[1]!r}")
    return ok


# (orden, respuesta esperada, espera antes en s). La base mide siempre 1000 mV: con la calibración, 90 grados.
CASOS_PID = [
    ("STATUS", "POS 90 90 150 0 MOV 0 STOP 1", 0),         # arranca con los servos sueltos
    ("ENABLE", "OK", 0),
    ("PIDSTAT", "PIDS 000 90.0 90.0 150.0 NA NA NA 90.0 90.0 150.0", 0.05),
    ("PID BASE 1 0 0", "ERR NOCAL", 0),
    ("CAL BASE 1000 90 1050 95", "ERR RANGO", 0),
    ("CAL BASE 1000 90 2000 180", "OK", 0),
    ("CAL BASE", "CAL BASE 1000 90 2000 180", 0),
    ("PID GRIPPER 1 0 0", "ERR ART", 0),
    ("PID BASE 6 0 0", "ERR RANGO", 0),
    ("PID BASE NAN 0 0", "ERR RANGO", 0),
    ("PID BASE 1 0", "ERR ARGS", 0),
    ("PID BASE 1 0 0", "OK", 0),
    ("MOVE BASE 95 0", "OK", 0.4),
    ("PIDSTAT", "PIDS 100 95.0 90.0 150.0 90.0 NA NA 100.0 90.0 150.0", 0.1),  # error 5, kp 1: orden 100
    ("MOVE BASE 120 0", "OK", 0),
    ("PIDSTAT", "PIDS 100 120.0 90.0 150.0 90.0 NA NA 135.0 90.0 150.0", 0.1),  # la corrección no pasa de 15
    ("PID BASE OFF", "OK", 0),
    ("PIDSTAT", "PIDS 000 120.0 90.0 150.0 90.0 NA NA 120.0 90.0 150.0", 0),
    ("MOVE BASE 140 0", "OK", 0),
    ("PID BASE 1 0 0", "ERR SENSOR BASE 1000", 0),  # 50 grados entre la referencia y lo medido: imposible
    ("MOVE BASE 90 0", "OK", 0),
    ("PID BASE 1 0 0", "OK", 0),
    ("MOVE BASE 140 0", "OK", 0),
    (None, "EVT SENSOR BASE 1000", 0.25),  # con el PID encendido: tras 5 lecturas así apaga ese PID
    ("STATUS", "POS 140 90 150 0 MOV 0 STOP 0", 0),   # sin soltar los servos
    ("PIDSTAT", "PIDS 000 140.0 90.0 150.0 90.0 NA NA 140.0 90.0 150.0", 0),   # el servo, en la referencia
    ("MOVE BASE 90 0", "OK", 0),
    ("PID BASE 1 0 0", "OK", 0),
    ("STOP", "OK STOP", 0),
    ("PIDSTAT", "PIDS 000 90.0 90.0 150.0 90.0 NA NA 90.0 90.0 150.0", 0),
]


def pid(destino: Path) -> bool:
    """El PID externo contra el ADS1115 de mentira (ver CASOS_PID)."""
    exe = compilar(destino, "fw_pid", ("-DUSAR_ADS1115=1",))
    c = ConexionProceso(exe)
    c.abrir()
    c.leer_linea(2)
    malos = 0
    for cmd, esperado, espera in CASOS_PID:
        time.sleep(espera)
        if cmd is not None:
            c.escribir_linea(cmd)
        real = c.leer_linea(1)
        if real != esperado:
            malos += 1
            print(f"     {cmd!r}: firmware={real!r}, se esperaba {esperado!r}")
    c.cerrar()
    print(f"{'OK  ' if not malos else 'FALLA'} PID externo en el firmware: {len(CASOS_PID)} pasos, {malos} diferencias")

    # El simulador con el mismo sensor fijo tiene que contestar lo mismo.
    sim = FirmwareSimulado()
    sim._mv = lambda i: (1000, 1200, 1100)[i]
    t, malos_sim, cola = 0.0, 0, []
    for cmd, esperado, espera in CASOS_PID:
        t += max(espera, 0.001) * 1000
        cola += sim.actualizar(t) if cmd is None else sim.procesar(cmd, t)
        real = cola.pop(0) if cola else None
        if real != esperado:
            malos_sim += 1
            print(f"     {cmd!r}: simulador={real!r}, se esperaba {esperado!r}")
    print(f"{'OK  ' if not malos_sim else 'FALLA'} PID externo en el simulador: {malos_sim} diferencias")
    return not malos and not malos_sim


def banco(exe: Path) -> bool:
    config = cargar_config()
    brazo = Brazo(ConexionProceso(exe), config)
    brazo.conectar()
    ctx = Contexto(brazo, config, OperadorAutomatico(), {"resistencia_minutos": 0.15, "gripper_ciclos": 2})
    resultados = ejecutar(PRUEBAS, ctx, al_terminar=lambda r: print(f"     {r.veredicto.value:<8}{r.id}: {r.detalle}"))
    brazo.cerrar()
    malos = [r for r in resultados if r.veredicto.value in ("FAIL", "ERROR")]
    print(f"{'OK  ' if not malos else 'FALLA'} banco completo contra el firmware real")
    return not malos


def main() -> int:
    if sys.platform == "win32":
        sys.exit("Esta herramienta no corre en Windows nativo; usa WSL o una Mac/Linux.")
    with tempfile.TemporaryDirectory() as tmp:
        exe = compilar(Path(tmp))
        ok = comparar(exe)
        ok = sensores(Path(tmp)) and ok
        ok = pid(Path(tmp)) and ok
        if "--banco" in sys.argv:
            ok = banco(exe) and ok
    print("\nTodo bien: firmware y simulador coinciden." if ok else "\nHay diferencias: revisa el firmware o el simulador.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

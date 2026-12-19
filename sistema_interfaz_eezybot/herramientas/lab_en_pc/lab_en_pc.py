"""Corre firmware/lab_dinamica en la computadora, sin Arduino ni robot, con un reloj virtual.

Es el mismo .ino que se sube a la placa, compilado para la PC. Quien lo usa decide qué leen los
potenciómetros (`leer(canal, t_ms)`: canal 0 el brazo y 1 el antebrazo; cuentas de 0 a 1023 en la rama del UNO,
mV en la del ESP8266, que se compila con `placa="esp8266"` y lee por un ADS1115 de mentira, ver Wire.h) y puede mirar todo lo que se les mandó a los servos.
Lo usa tests/test_pid.py. Necesita un compilador de C++ (clang++ o g++).
"""
from __future__ import annotations

import ctypes
import shutil
import subprocess
from pathlib import Path

AQUI = Path(__file__).resolve().parent
FIRMWARE = AQUI.parent.parent / "firmware" / "lab_dinamica" / "lab_dinamica.ino"
PINES = {5: "BASE", 3: "BRAZO", 4: "ANTEBRAZO", 2: "GRIPPER",          # UNO: pines directos
         100: "BASE", 101: "BRAZO", 102: "ANTEBRAZO", 103: "GRIPPER"}  # ESP8266: 100 + canal del PCA9685
PLACAS = {"uno": [], "esp8266": ["-DUSAR_PCA9685=1"]}

_SERVO = ctypes.CFUNCTYPE(None, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_double)
_LEER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_double)


def compilador() -> str | None:
    return shutil.which("clang++") or shutil.which("g++")


def compilar(destino: Path, fuente: Path = FIRMWARE, placa: str = "uno") -> Path:
    """Compila el firmware como biblioteca, con la rama de esa placa. Falla si hay errores o advertencias."""
    cpp, lib = destino / "lab.cpp", destino / "lab_en_pc.so"
    cpp.write_text(fuente.read_text(encoding="utf-8"), encoding="utf-8")
    r = subprocess.run([compilador(), "-std=c++11", "-Wall", "-Wextra", "-shared", "-fPIC", "-I", str(AQUI),
                        *PLACAS[placa], "-include", "Arduino.h", str(cpp), str(AQUI / "puente.cpp"), "-o", str(lib)],
                       capture_output=True, text=True)
    if r.returncode != 0 or r.stderr.strip():
        raise RuntimeError("el firmware no compila limpio en la PC:\n" + r.stderr)
    return lib


class LabEnPC:
    """Una placa recién encendida. `eventos` guarda (t_ms, articulación, qué, grados) de los servos."""

    _copias = 0

    def __init__(self, lib: Path, leer):
        # Cada placa usa su propia copia de la biblioteca: así arranca con las variables en cero.
        LabEnPC._copias += 1
        copia = lib.with_name(f"{lib.stem}_{LabEnPC._copias}.so")
        shutil.copy(lib, copia)
        self._c = ctypes.CDLL(str(copia))
        self._c.pc_salida.restype = ctypes.c_char_p
        self._c.pc_ahora_ms.restype = ctypes.c_double
        self._c.pc_enviar.argtypes = [ctypes.c_char_p, ctypes.c_double]
        self._c.pc_correr.argtypes = [ctypes.c_int, ctypes.c_double]
        self.leer, self.eventos, self.sujetos = leer, [], set()
        self._fallas: list[Exception] = []
        self._servo, self._adc = _SERVO(self._al_servo), _LEER(self._al_leer)  # hay que guardarlas vivas
        self._c.pc_conectar(self._servo, self._adc)
        self.saludo = self._correr(0)

    def _al_servo(self, evento, pin, valor, t):
        art, que = PINES[pin], ("pulso", "sujeto", "suelto")[evento]
        (self.sujetos.discard if que == "suelto" else self.sujetos.add)(art)
        self.eventos.append((t, art, que, None if que == "suelto" else (valor - 500) * 180 / 1900))

    def _al_leer(self, canal, t):
        try:
            return int(self.leer(canal, t))
        except Exception as e:  # ctypes se traga las excepciones: se guardan y se lanzan al terminar
            self._fallas.append(e)
            return 0

    def _correr(self, que, tope_ms=60_000.0) -> list[str]:
        termino = self._c.pc_correr(que, tope_ms)
        if self._fallas:
            raise self._fallas[0]
        lineas = self._c.pc_salida().decode().splitlines()
        if not termino:
            raise TimeoutError(f"el firmware no terminó; respondió {lineas[-3:]}")
        return lineas

    @property
    def ahora_ms(self) -> float:
        return self._c.pc_ahora_ms()

    def orden(self, texto: str, interrumpir_en_ms: float | None = None, con: str = "x") -> list[str]:
        """Manda una línea y devuelve lo que respondió. Con `interrumpir_en_ms`, llega `con` a mitad de camino."""
        self._c.pc_enviar((texto + "\n").encode(), 0.0)
        if interrumpir_en_ms is not None:
            self._c.pc_enviar(con.encode(), interrumpir_en_ms)
        return self._correr(1)

    def ordenes(self, art: str, desde_ms: float = 0.0) -> list[tuple[float, float]]:
        """(t_ms, grados) de cada orden que recibió un servo, contando la de cuando lo sujetan."""
        return [(t, g) for t, a, que, g in self.eventos if a == art and que != "suelto" and t >= desde_ms]

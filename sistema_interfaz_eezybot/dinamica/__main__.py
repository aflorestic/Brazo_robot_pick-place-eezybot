"""Laboratorio de dinámica del EEZYbotARM.

    .venv/bin/python -m dinamica sesion1        # Tablas 1 y 2 + gráficas
    .venv/bin/python -m dinamica sesion2        # verificación del modelo, Tablas 3 y 4 + gráficas
    .venv/bin/python -m dinamica calibrar ...   # Actividad 7 (con el Arduino)
    .venv/bin/python -m dinamica capturar ...   # Actividad 8 (con el Arduino)
    .venv/bin/python -m dinamica analizar ...   # Actividad 9
    .venv/bin/python -m dinamica pid            # ajuste del PID del antebrazo (simulado)
"""
import sys

# En Windows la consola puede no ser UTF-8: sin esto, "ᵀ", "≈" o "τ" harían fallar sesion2.
for _flujo in (sys.stdout, sys.stderr):
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def main() -> None:
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.argv = [f"dinamica {orden}"] + sys.argv[2:]
    if orden == "sesion1":
        from .sesion1 import main as m
    elif orden == "sesion2":
        from .sesion2 import main as m
    elif orden == "calibrar":
        from .lab.calibrar import main as m
    elif orden == "capturar":
        from .lab.capturar import main as m
    elif orden == "analizar":
        from .lab.analizar import main as m
    elif orden == "simular3":
        from .lab.simular_sesion3 import main as m
    elif orden == "pid":
        from .lab.pid import main as m
    elif orden == "sintetico":
        from .lab.sintetico import main as m
    else:
        print(__doc__)
        sys.exit(0 if orden in ("", "-h", "--help") else 2)
    m()


main()

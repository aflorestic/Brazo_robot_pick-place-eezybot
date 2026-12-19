import sys

# En Windows la consola puede no ser UTF-8: sin esto, "°" o "·" harían fallar los mensajes.
for _flujo in (sys.stdout, sys.stderr):
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from .cli import main  # noqa: E402

sys.exit(main())

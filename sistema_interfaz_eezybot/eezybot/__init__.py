"""Backend del software de pruebas del EEZYbotARM MK1."""
from .brazo import Brazo
from .conexion import ConexionSerie, detectar_arduino, listar_puertos
from .config import Config, cargar as cargar_config
from .protocolo import ARTICULACIONES, ErrorComando, ErrorRobot, Estado, SinRespuesta
from .simulador import ConexionSimulada

__all__ = [
    "ARTICULACIONES",
    "Brazo",
    "Config",
    "ConexionSerie",
    "ConexionSimulada",
    "ErrorComando",
    "ErrorRobot",
    "Estado",
    "SinRespuesta",
    "cargar_config",
    "detectar_arduino",
    "listar_puertos",
]

__version__ = "0.1.0"

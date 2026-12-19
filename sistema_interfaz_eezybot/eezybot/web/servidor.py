"""Servidor web local (solo biblioteca estándar).

    python -m eezybot web          # abre http://127.0.0.1:8765 en el navegador
"""
from __future__ import annotations

import json
import mimetypes
import queue
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from ..config import ErrorConfig
from ..protocolo import ErrorRobot
from .servicio import Ocupado, Servicio, _carpeta_reporte

_AQUI = Path(__file__).resolve().parent
# La interfaz React compilada (interfaz/ → npm run build) vive en app/. Si no está, se usa la versión
# clásica sin compilar de estaticos/.
ESTATICOS = _AQUI / "app" if (_AQUI / "app" / "index.html").is_file() else _AQUI / "estaticos"
ARCHIVOS_REPORTE = {"reporte.md", "resultados.csv", "resultados.json", "protocolo.log"}


class Manejador(BaseHTTPRequestHandler):
    servicio: Servicio  # lo asigna crear_servidor
    server_version = "EEZYbot"

    # ------------------------------------------------------------ rutas
    def do_GET(self):
        ruta = urlparse(self.path).path
        if ruta == "/api/eventos":
            return self._eventos()
        if ruta.startswith("/api/"):
            return self._api("GET", ruta, None)
        if ruta.startswith("/reportes/"):
            return self._archivo_reporte(ruta)
        return self._estatico(ruta)

    def do_POST(self):
        ruta = urlparse(self.path).path
        largo = int(self.headers.get("Content-Length") or 0)
        try:
            cuerpo = json.loads(self.rfile.read(largo) or b"{}") if largo else {}
        except json.JSONDecodeError:
            return self._json({"error": "El cuerpo no es JSON válido"}, HTTPStatus.BAD_REQUEST)
        if not isinstance(cuerpo, dict):
            return self._json({"error": "Se esperaba un objeto JSON"}, HTTPStatus.BAD_REQUEST)
        return self._api("POST", ruta, cuerpo)

    def _api(self, metodo: str, ruta: str, cuerpo: dict | None):
        s = self.servicio
        rutas = {
            ("GET", "/api/resumen"): lambda: s.resumen(),
            ("GET", "/api/puertos"): lambda: s.puertos(),
            ("GET", "/api/pruebas"): lambda: s.lista_pruebas(),
            ("GET", "/api/reportes"): lambda: s.reportes(),
            ("POST", "/api/conectar"): lambda: s.conectar(cuerpo.get("modo", "serie"), cuerpo.get("puerto")),
            ("POST", "/api/desconectar"): lambda: s.desconectar(),
            ("POST", "/api/mover"): lambda: s.mover(cuerpo.get("pose", {}), _ms(cuerpo)),
            ("POST", "/api/seguir"): lambda: s.seguir(cuerpo.get("pose", {})),
            ("POST", "/api/ir"): lambda: s.ir(*_punto(cuerpo), _ms(cuerpo)),
            ("POST", "/api/cinematica/directa"): lambda: s.directa(cuerpo.get("pose", {})),
            ("POST", "/api/cinematica/inversa"): lambda: s.inversa(*_punto(cuerpo)),
            ("POST", "/api/gripper"): lambda: s.gripper(bool(cuerpo.get("abrir"))),
            ("POST", "/api/home"): lambda: s.home(),
            ("POST", "/api/velocidad"): lambda: s.velocidad(int(cuerpo.get("grados_s", 60))),
            ("POST", "/api/aceleracion"): lambda: s.aceleracion(int(cuerpo.get("grados_s2", 240))),
            ("POST", "/api/parar"): lambda: s.parar(),
            ("POST", "/api/habilitar"): lambda: s.habilitar(),
            ("POST", "/api/comando"): lambda: {"respuesta": s.comando(str(cuerpo.get("linea", "")).strip())},
            ("POST", "/api/calibracion/probar"): lambda: s.probar_calibracion(cuerpo.get("articulacion", ""), int(cuerpo.get("grados"))),
            ("POST", "/api/calibracion"): lambda: s.guardar_calibracion(cuerpo.get("articulaciones", {})),
            ("POST", "/api/pruebas/ejecutar"): lambda: s.ejecutar_pruebas(
                list(cuerpo.get("ids", [])), bool(cuerpo.get("automatico")), dict(cuerpo.get("opciones") or {})),
            ("POST", "/api/pruebas/cancelar"): lambda: s.cancelar_pruebas(),
            ("GET", "/api/pid"): lambda: s.pid_resumen(),
            ("POST", "/api/pid/punto"): lambda: s.pid_punto(cuerpo.get("articulacion", ""), int(cuerpo.get("numero", 0)),
                                                            int(cuerpo.get("grados"))),
            ("POST", "/api/pid/borrar_puntos"): lambda: s.pid_borrar_puntos(cuerpo.get("articulacion", "")),
            ("POST", "/api/pid/ganancias"): lambda: s.pid_ganancias(cuerpo.get("articulacion", ""), cuerpo.get("kp"),
                                                                    cuerpo.get("ki"), cuerpo.get("kd"), cuerpo.get("tolerancia")),
            ("POST", "/api/pid/encender"): lambda: s.pid_encender(cuerpo.get("articulacion", ""), bool(cuerpo.get("encender"))),
            ("POST", "/api/pid/corregir"): lambda: s.pid_corregir(cuerpo.get("articulacion", ""), float(cuerpo.get("grados"))),
            ("POST", "/api/pid/cancelar"): lambda: s.pid_cancelar(),
            ("POST", "/api/pid/barrido"): lambda: s.pid_barrido(
                cuerpo.get("articulacion", ""), *(None if cuerpo.get(k) in (None, "") else int(cuerpo[k]) for k in ("desde", "hasta")),
                int(cuerpo.get("paso", 10))),
            ("POST", "/api/pid/ensayo"): lambda: s.pid_ensayo(cuerpo.get("articulacion", ""), int(cuerpo.get("desde")),
                                                              int(cuerpo.get("hasta"))),
            ("POST", "/api/pruebas/responder"): lambda: s.responder(cuerpo.get("valor")),
        }
        if metodo == "GET" and ruta.startswith("/api/reportes/"):
            accion = lambda: s.reporte(unquote(ruta.removeprefix("/api/reportes/")))  # noqa: E731
        else:
            accion = rutas.get((metodo, ruta))
        if accion is None:
            return self._json({"error": "Ruta desconocida"}, HTTPStatus.NOT_FOUND)
        try:
            resultado = accion()
        except Ocupado as e:
            return self._json({"error": str(e)}, HTTPStatus.CONFLICT)
        except FileNotFoundError:
            return self._json({"error": "No existe ese reporte"}, HTTPStatus.NOT_FOUND)
        except (ValueError, TypeError, KeyError, OverflowError, ErrorConfig) as e:
            return self._json({"error": str(e) or "Datos inválidos"}, HTTPStatus.BAD_REQUEST)
        except ErrorRobot as e:
            return self._json({"error": str(e)}, HTTPStatus.BAD_GATEWAY)
        return self._json({"ok": True} if resultado is None else resultado)

    # ------------------------------------------------------------ respuestas
    def _json(self, datos, estado=HTTPStatus.OK):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _enviar_archivo(self, archivo: Path, tipo: str | None = None):
        datos = archivo.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", tipo or mimetypes.guess_type(archivo.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(datos)

    def _estatico(self, ruta: str):
        nombre = "index.html" if ruta in ("", "/") else unquote(ruta.lstrip("/"))
        archivo = (ESTATICOS / nombre).resolve()
        if ESTATICOS not in archivo.parents or not archivo.is_file():
            return self._json({"error": "No encontrado"}, HTTPStatus.NOT_FOUND)
        tipos = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".html": "text/html; charset=utf-8", ".svg": "image/svg+xml"}
        return self._enviar_archivo(archivo, tipos.get(archivo.suffix))

    def _archivo_reporte(self, ruta: str):
        partes = unquote(ruta).strip("/").split("/")
        if len(partes) != 3 or partes[2] not in ARCHIVOS_REPORTE:
            return self._json({"error": "No encontrado"}, HTTPStatus.NOT_FOUND)
        try:
            carpeta = _carpeta_reporte(partes[1])
        except FileNotFoundError:
            return self._json({"error": "No existe ese reporte"}, HTTPStatus.NOT_FOUND)
        return self._enviar_archivo(carpeta / partes[2], "text/plain; charset=utf-8")

    def _eventos(self):
        """Server-Sent Events: el navegador recibe estado, tráfico y pruebas al instante."""
        cola = self.servicio.difusor.suscribir()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            inicial = json.dumps({"tipo": "conexion", **self.servicio.resumen()}, ensure_ascii=False)
            self.wfile.write(f"data: {inicial}\n\n".encode("utf-8"))
            self.wfile.flush()
            while self.servicio._vivo:
                try:
                    mensaje = cola.get(timeout=15)
                    self.wfile.write(f"data: {mensaje}\n\n".encode("utf-8"))
                except queue.Empty:
                    self.wfile.write(b": sigo aqui\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            self.servicio.difusor.desuscribir(cola)

    def log_message(self, formato, *args):  # silencio: la consola es para el usuario
        pass


def _punto(cuerpo: dict) -> tuple[float, float, float]:
    """x, y, z en mm del cuerpo de la petición (que sean números finitos lo revisa la cinemática)."""
    try:
        return float(cuerpo["x"]), float(cuerpo["y"]), float(cuerpo["z"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Se esperaba un punto: x, y, z en mm") from None


def _ms(cuerpo: dict) -> int | None:
    """Duración opcional del movimiento. El rango (0 o de 100 a 60000) lo revisa el firmware."""
    ms = cuerpo.get("ms")
    if ms is None:
        return None
    try:
        valor = float(ms)
        if isinstance(ms, bool) or not valor.is_integer():  # también descarta inf y NaN
            raise ValueError
        return int(valor)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("ms debe ser un número entero de milisegundos") from None


def crear_servidor(servicio: Servicio, host: str = "127.0.0.1", puerto: int = 8765) -> ThreadingHTTPServer:
    manejador = type("ManejadorEEZYbot", (Manejador,), {"servicio": servicio})
    servidor = ThreadingHTTPServer((host, puerto), manejador)
    servidor.daemon_threads = True
    return servidor


def iniciar(host: str = "127.0.0.1", puerto: int = 8765, ruta_config=None, abrir: bool = True,
            conectar: str | None = None) -> None:
    servicio = Servicio(ruta_config)
    servidor = crear_servidor(servicio, host, puerto)
    url = f"http://{host}:{puerto}"
    if conectar:
        try:
            servicio.conectar(conectar)
        except (ErrorRobot, ValueError) as e:
            print(f"Aviso: no se pudo conectar al iniciar: {e}")
    print(f"Banco EEZYbot en {url}  (Ctrl+C para cerrar)")
    if abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando…")
    finally:
        servicio.cerrar()
        servidor.server_close()

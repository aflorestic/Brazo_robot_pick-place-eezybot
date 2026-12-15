"""Línea de comandos: python -m eezybot <orden> [opciones]

Ejemplos:
    python -m eezybot puertos
    python -m eezybot --sim estado
    python -m eezybot mover BASE 120 --ms 800
    python -m eezybot donde                     # dónde está la pinza (X, Y, Z en mm)
    python -m eezybot --sim ir 150 0 100        # llevar la pinza a un punto
    python -m eezybot consola
    python -m eezybot pruebas
    python -m eezybot --sim pruebas --auto --solo conexion,limites,parada
    python -m eezybot web                       # interfaz en el navegador
    python -m eezybot firmware subir --placa uno
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import banco, cinematica
from .brazo import Brazo
from .conexion import ConexionSerie, detectar_arduino, listar_puertos
from .config import ErrorConfig, cargar
from .protocolo import ARTICULACIONES, ErrorComando, ErrorRobot
from .simulador import ConexionSimulada

CARPETA_FIRMWARE = Path(__file__).resolve().parent.parent / "firmware" / "eezybot_fw"
PLACAS = {
    "uno": "arduino:avr:uno",
    "nano": "arduino:avr:nano:cpu=atmega328",
    "nano-viejo": "arduino:avr:nano:cpu=atmega328old",  # clones con bootloader antiguo
    "mega": "arduino:avr:mega",
    # ESP8266 por USB: requieren el núcleo esp8266:esp8266 (ver README, sección 2)
    "nodemcu": "esp8266:esp8266:nodemcuv2",
    "d1mini": "esp8266:esp8266:d1_mini",
}
URL_NUCLEO_ESP8266 = "https://arduino.esp8266.com/stable/package_esp8266com_index.json"

# Colores ANSI solo si la salida es una terminal (en un archivo o tubería queda texto limpio).
_COLOR = sys.stdout.isatty()
if _COLOR and sys.platform == "win32":
    import os

    os.system("")  # activa los colores ANSI en la consola de Windows 10/11
_TONOS = {"verde": "32", "rojo": "31", "amarillo": "33", "gris": "90", "negrita": "1"}


def tono(texto: str, color: str) -> str:
    return f"\033[{_TONOS[color]}m{texto}\033[0m" if _COLOR else texto


VEREDICTO_COLOR = {"PASS": "verde", "FAIL": "rojo", "ERROR": "amarillo", "OMITIDA": "gris"}


class ErrorUso(Exception):
    pass


def crear_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m eezybot", description="Backend de pruebas del EEZYbotARM MK1")
    p.add_argument("--puerto", help="Puerto del Arduino, p. ej. /dev/cu.usbmodem1101 (por defecto lo detecta)")
    p.add_argument("--sim", action="store_true", help="Usar el simulador en vez del robot")
    p.add_argument("--sim-escala", type=float, default=1.0, metavar="X", help="Con --sim: acelerar el tiempo X veces")
    p.add_argument("--config", help="Ruta de calibracion.json")
    p.add_argument("-v", "--verbose", action="store_true", help="Mostrar cada línea enviada y recibida")
    sub = p.add_subparsers(dest="orden", required=True, metavar="orden")

    sub.add_parser("puertos", help="Listar puertos serie")
    sub.add_parser("ping", help="Comprobar que el firmware responde")
    sub.add_parser("estado", help="Posición de cada articulación")
    se = sub.add_parser("sensores", help="Voltaje de los potenciómetros (ADS1115) junto al ángulo ordenado")
    se.add_argument("--veces", type=int, default=1, help="cuántas lecturas (0 = hasta Ctrl+C)")
    se.add_argument("--cada", type=float, default=0.5, help="segundos entre lecturas")

    m = sub.add_parser("mover", help="Mover una articulación")
    m.add_argument("articulacion", type=str.upper, choices=ARTICULACIONES)
    m.add_argument("grados", type=int)
    m.add_argument("--ms", type=int, help="Duración del movimiento")

    h = sub.add_parser("home", help="Ir a la posición de reposo")
    h.add_argument("--ms", type=int)

    g = sub.add_parser("gripper", help="Abrir o cerrar el gripper")
    g.add_argument("accion", choices=["abrir", "cerrar"])

    d = sub.add_parser("donde", help="Dónde está la pinza: X, Y, Z en mm (X al frente, Y a la izquierda, Z altura)")
    d.add_argument("angulos", nargs="*", type=float, metavar="GRADOS",
                   help="BASE BRAZO ANTEBRAZO: calcula con esos ángulos, sin conectar el robot")

    i = sub.add_parser("ir", help="Llevar la pinza a un punto X Y Z en mm (cinemática inversa)")
    i.add_argument("x", type=float, help="Hacia el frente del robot")
    i.add_argument("y", type=float, help="Hacia su izquierda (negativo: a su derecha)")
    i.add_argument("z", type=float, help="Altura sobre la mesa")
    i.add_argument("--ms", type=int, help="Duración del movimiento")
    i.add_argument("--calcular", action="store_true", help="Solo mostrar los ángulos, sin conectar ni mover")
    i.add_argument("--si", action="store_true", help="Con el robot real, mover sin preguntar antes")

    sub.add_parser("consola", help="Enviar comandos del protocolo a mano (y además: donde, ir X Y Z)")

    w = sub.add_parser("web", help="Abrir la interfaz en el navegador")
    w.add_argument("--host", default="127.0.0.1", help="Dirección (por defecto solo esta computadora)")
    w.add_argument("--puerto-web", type=int, default=8765)
    w.add_argument("--no-abrir", action="store_true", help="No abrir el navegador")

    f = sub.add_parser("firmware", help="Compilar o subir el firmware con arduino-cli")
    f.add_argument("accion", choices=["compilar", "subir"])
    f.add_argument("--placa", choices=sorted(PLACAS), default="uno")

    t = sub.add_parser("pruebas", help="Ejecutar el banco de pruebas")
    t.add_argument("--solo", help="IDs separados por coma (ver --lista)")
    t.add_argument("--lista", action="store_true", help="Mostrar las pruebas disponibles y salir")
    t.add_argument("--auto", action="store_true", help="Sin preguntas al operador (las visuales quedan sin confirmar)")
    t.add_argument("--resistencia-min", type=float, help="Minutos de la prueba de resistencia")
    t.add_argument("--gripper-ciclos", type=int, help="Ciclos de la prueba del gripper")
    return p


def crear_brazo(args, config, registro=None) -> Brazo:
    if args.sim:
        conexion = ConexionSimulada(escala=args.sim_escala)
    else:
        puerto = args.puerto or config.puerto or detectar_arduino()
        if not puerto:
            raise ErrorUso(
                "No encontré un Arduino (o hay más de uno). Conéctalo, revisa `python -m eezybot puertos` "
                "y usa --puerto, o prueba sin robot con --sim"
            )
        conexion = ConexionSerie(puerto)

    if args.verbose:
        anterior = registro

        def registro(t, direccion, linea):  # noqa: F811
            print(f"      {direccion} {linea}")
            if anterior:
                anterior(t, direccion, linea)

    brazo = Brazo(conexion, config, registro)
    try:
        info = brazo.conectar()
    except ErrorRobot:
        brazo.cerrar()
        raise
    except Exception as e:  # p. ej. el puerto no existe o está ocupado por el Monitor Serie
        brazo.cerrar()
        raise ErrorUso(f"No se pudo abrir {conexion.descripcion}: {e}") from None
    print(f"Conectado a {conexion.descripcion} · firmware {info['firmware']} v{info['version']}")
    return brazo


def mostrar_estado(estado) -> None:
    partes = [f"{a} {g}°" for a, g in estado.posiciones.items()]
    extra = " · DETENIDO (usa ENABLE)" if estado.detenido else (" · moviéndose" if estado.moviendo else "")
    print("Posición: " + " · ".join(partes) + extra)


def orden_sensores(brazo, veces: int, cada: float) -> None:
    """Lee los potenciómetros varias veces, con el ángulo que el firmware cree tener al lado (para calibrar)."""
    n = 0
    try:
        while veces <= 0 or n < veces:
            if n:
                time.sleep(max(cada, 0.05))
            mv = brazo.sensores()
            if mv is None:
                raise ErrorRobot("La placa no tiene el ADS1115: no está activado en el firmware (USAR_ADS1115) o no "
                                 "responde (revisa SDA, SCL, VDD a 3V3, GND y ADDR a GND)")
            pos = brazo.estado().posiciones
            print(" · ".join(f"{a} {pos[a]}° {'—' if v is None else f'{v / 1000:.3f} V'}" for a, v in mv.items()), flush=True)
            n += 1
    except KeyboardInterrupt:
        print()


def mostrar_donde(posiciones) -> None:
    pose = " · ".join(f"{a} {posiciones[a]:g}°" for a in cinematica.ARTICULACIONES_BRAZO)
    print(f"Pinza en {cinematica.directa(posiciones)}  ({pose})")


def mostrar_solucion(s: cinematica.Solucion) -> None:
    pose = " · ".join(f"{a} {g}°" for a, g in s.pose.items())
    print(f"Para llegar a {s.pedido}: {pose}  (queda a {s.error_mm:.1f} mm, el servo va de a 1°)")


def activar(brazo: Brazo) -> None:
    """La placa arranca con los servos sueltos (firmware 0.3): antes de una orden que mueve, los activa."""
    if brazo.estado().detenido:
        print(tono("Activando los servos: cada uno va primero a su posición de reposo (HOME).", "amarillo"))
        brazo.habilitar()


def mover_a(brazo: Brazo, solucion: cinematica.Solucion, ms: int | None = None) -> None:
    """Mueve BASE, BRAZO y ANTEBRAZO a la vez a los ángulos de la cinemática inversa."""
    estado = brazo.mover_varias(solucion.pose, ms)
    mostrar_estado(estado)
    mostrar_donde(estado.posiciones)


def orden_consola(brazo: Brazo, config) -> None:
    print("Escribe comandos del protocolo (PING, STATUS, MOVE BASE 120 800, GRIP OPEN, STOP, ENABLE...).")
    print("Además: 'donde' (posición de la pinza en mm) e 'ir X Y Z' (llevarla a un punto). 'salir' para terminar.")
    if brazo.estado().detenido:
        print("Los servos están sueltos (así arranca la placa): escribe ENABLE para activarlos; cada uno va a su HOME.")
    while True:
        try:
            linea = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if linea.lower() in ("salir", "exit", "quit"):
            break
        if not linea:
            for espontanea in brazo.escuchar(0.05):
                print(f"< {espontanea}")
            continue
        palabras = linea.split()
        if palabras[0].lower() in ("donde", "ir"):
            try:
                if palabras[0].lower() == "donde":
                    mostrar_donde(brazo.estado().posiciones)
                elif (punto := _numeros(palabras[1:])) and len(punto) == 3:
                    solucion = cinematica.inversa(*punto, config, actual=brazo.estado().posiciones)
                    mostrar_solucion(solucion)
                    activar(brazo)
                    mover_a(brazo, solucion)
                else:
                    print("Uso: ir X Y Z  (en mm, p. ej. ir 150 0 100)")
            except (ValueError, ErrorRobot) as e:
                print(f"Error: {e}")
            continue
        try:
            respuesta = brazo.comando(linea)
        except ErrorComando as e:
            respuesta = e.linea
            if e.codigo == "STOPPED":
                respuesta += "  (servos sueltos: escribe ENABLE)"
        # Lo que llegó solo (READY, EVT WATCHDOG) antes de la respuesta.
        for _, evento in brazo.eventos:
            print(f"< {evento}")
        brazo.eventos.clear()
        print(f"< {respuesta}")


def _numeros(textos: list[str]) -> list[float] | None:
    try:
        return [float(t.replace(",", ".")) for t in textos]
    except ValueError:
        return None


def orden_pruebas(args, config) -> int:
    if args.lista:
        for p in banco.PRUEBAS:
            marca = " (pide confirmación visual)" if p.requiere_operador else ""
            print(f"  {p.id:<14} {p.nombre}: {p.descripcion}{marca}")
        return 0

    seleccion = banco.PRUEBAS
    if args.solo:
        ids = [i.strip() for i in args.solo.split(",") if i.strip()]
        desconocidas = [i for i in ids if i not in banco.POR_ID]
        if desconocidas:
            raise ErrorUso(f"Pruebas desconocidas: {', '.join(desconocidas)}. Usa --lista")
        seleccion = [banco.POR_ID[i] for i in ids]

    sesion = banco.Sesion()
    try:
        brazo = crear_brazo(args, config, sesion.registrar)
    except Exception:
        sesion.descartar()
        raise
    operador = banco.OperadorAutomatico(print) if args.auto else banco.OperadorConsola()
    ctx = banco.Contexto(
        brazo, config, operador,
        opciones={"resistencia_minutos": args.resistencia_min, "gripper_ciclos": args.gripper_ciclos},
    )
    print(f"{len(seleccion)} pruebas · {'modo automático' if args.auto else 'con operador'}\n")

    def al_empezar(p):
        print(tono(f"> {p.nombre}", "negrita"))

    def al_terminar(r):
        etiqueta = tono(f"{r.veredicto.value:<7}", VEREDICTO_COLOR[r.veredicto.value])
        print(f"  {etiqueta} {r.duracion_s:6.1f} s  {r.detalle}\n")

    try:
        resultados = banco.ejecutar(seleccion, ctx, al_empezar, al_terminar)
    finally:
        brazo.cerrar()
    carpeta = sesion.guardar(resultados, {
        "conexion": brazo.conexion.descripcion,
        "firmware": f"{brazo.info['firmware']} v{brazo.info['version']}" if brazo.info else "?",
        "configuracion": str(config.ruta),
        "modo": "automático" if args.auto else "con operador",
    })
    malos = [r for r in resultados if r.veredicto in (banco.Veredicto.FAIL, banco.Veredicto.ERROR)]
    resumen = tono("Todo aprobado", "verde") if not malos else tono(f"{len(malos)} prueba(s) con problemas", "rojo")
    print(f"{resumen} · reporte en {carpeta}")
    return 1 if malos else 0


def orden_ir(args, config) -> int:
    # Se calcula antes de conectar: si el punto no se alcanza, ni se abre el puerto (que reinicia el Arduino).
    solucion = cinematica.inversa(args.x, args.y, args.z, config)
    mostrar_solucion(solucion)
    if args.calcular:
        return 0
    if not args.sim and not args.si:
        if not sys.stdin.isatty():
            print("No se movió nada: sin una terminal no puedo preguntar. Agrega --si para mover igual.")
            return 1
        print("Ojo: todavía no se comprobó en el brazo real hacia dónde giran BRAZO y ANTEBRAZO (README, sección Calibrar).")
        if input("Esto mueve el robot real. ¿Seguir? [s/N] ").strip().lower() not in ("s", "si", "sí"):
            print("No se movió nada.")
            return 1
    brazo = crear_brazo(args, config)
    try:
        activar(brazo)
        mover_a(brazo, solucion, args.ms)
    finally:
        brazo.cerrar()
    return 0


def orden_firmware(args, config) -> int:
    cli = shutil.which("arduino-cli")
    if cli is None:
        raise ErrorUso("No encontré arduino-cli. Instálalo (Mac: brew install arduino-cli; Windows y Linux: "
                       "https://arduino.github.io/arduino-cli/latest/installation/) o sube el firmware con el Arduino IDE")
    fqbn = PLACAS[args.placa]
    es_esp = fqbn.startswith("esp8266:")
    comando = [cli, "compile", "--fqbn", fqbn, "--warnings", "default"]
    if args.accion == "subir":
        puerto = args.puerto or config.puerto or detectar_arduino()
        if not puerto:
            raise ErrorUso("No encontré el Arduino para subir el firmware. Conéctalo o usa --puerto")
        comando += ["--upload", "--port", puerto]
        print(f"Compilando y subiendo a {args.placa} en {puerto}… (cierra el Monitor Serie y la interfaz web)", flush=True)
    else:
        print(f"Compilando para {args.placa} ({fqbn})…", flush=True)
    resultado = subprocess.run(comando + [str(CARPETA_FIRMWARE)])
    if resultado.returncode != 0:
        if es_esp:
            print("Error: arduino-cli falló. Si dice que falta la plataforma: "
                  f"arduino-cli core install esp8266:esp8266 --additional-urls {URL_NUCLEO_ESP8266}. "
                  "Si no sube, mantén apretado el botón FLASH de la placa al empezar a subir.", file=sys.stderr)
        else:
            print("Error: arduino-cli falló. Si dice que falta la plataforma: arduino-cli core install arduino:avr. "
                  "Si es un Nano clon que no sube, prueba --placa nano-viejo.", file=sys.stderr)
        return 2
    placa = "El ESP8266" if es_esp else "El Arduino"
    print(tono("Listo", "verde") + (f": {placa.lower()} ya tiene el firmware nuevo." if args.accion == "subir" else "."))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = crear_parser().parse_args(argv)
    try:
        if args.orden == "puertos":
            puertos = listar_puertos()
            for dev, desc in puertos:
                print(f"  {dev}  {desc}")
            if not puertos:
                print("  (no hay puertos serie)")
            sugerido = detectar_arduino()
            print(f"Arduino detectado: {sugerido}" if sugerido else "No se detectó un único Arduino.")
            return 0

        config = cargar(args.config)
        if args.orden == "pruebas":
            return orden_pruebas(args, config)
        if args.orden == "firmware":
            return orden_firmware(args, config)
        if args.orden == "ir":
            return orden_ir(args, config)
        if args.orden == "donde" and args.angulos:
            if len(args.angulos) != 3:
                raise ErrorUso("donde necesita tres ángulos: BASE BRAZO ANTEBRAZO (o ninguno, para preguntarle al robot)")
            mostrar_donde(dict(zip(cinematica.ARTICULACIONES_BRAZO, args.angulos)))
            return 0
        if args.orden == "web":
            from .web import iniciar

            iniciar(args.host, args.puerto_web, args.config, abrir=not args.no_abrir,
                    conectar="sim" if args.sim else None)
            return 0

        brazo = crear_brazo(args, config)
        try:
            if args.orden == "ping":
                print(f"PONG en {brazo.ping() * 1000:.1f} ms")
            elif args.orden == "estado":
                mostrar_estado(brazo.estado())
            elif args.orden == "sensores":
                orden_sensores(brazo, args.veces, args.cada)
            elif args.orden == "donde":
                mostrar_donde(brazo.estado().posiciones)
            elif args.orden in ("mover", "home", "gripper"):
                activar(brazo)
            if args.orden == "mover":
                mostrar_estado(brazo.mover(args.articulacion, args.grados, args.ms))
            elif args.orden == "home":
                mostrar_estado(brazo.home(args.ms))
            elif args.orden == "gripper":
                mostrar_estado(brazo.gripper(abrir=args.accion == "abrir"))
            elif args.orden == "consola":
                orden_consola(brazo, config)
        finally:
            brazo.cerrar()
        return 0
    except ErrorComando as e:
        print(f"Error: {e}", file=sys.stderr)
        if e.codigo == "LIMIT":
            art, minimo, maximo = e.parametros
            print("   Esa combinación choca: ANTEBRAZO más BRAZO debe quedar entre "
                  f"{minimo} y {maximo}" if art == "CODO" else f"   Rango permitido para {art}: {minimo}..{maximo}°", file=sys.stderr)
        return 2
    except (ErrorUso, ErrorConfig, ErrorRobot, ValueError) as e:  # ValueError: p. ej. ir nan 0 100
        print(f"Error: {e}", file=sys.stderr)
        return 2
    except ImportError as e:
        print(f"Error: falta una dependencia ({e.name}). Ejecuta: pip install -r requirements.txt", file=sys.stderr)
        return 2

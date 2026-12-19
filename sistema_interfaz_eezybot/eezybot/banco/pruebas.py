"""Las pruebas de funcionamiento del brazo.

Para agregar una prueba: escribe una función que reciba el Contexto,
use verificar(...) para los criterios y devuelva un Informe; luego
agrégala a la lista PRUEBAS al final del archivo.
"""
from __future__ import annotations

from statistics import mean

from ..brazo import Brazo
from ..protocolo import ErrorComando, ErrorRobot, SinRespuesta, parsear_info
from .base import Contexto, FalloPrueba, Informe, Prueba, PruebaOmitida, verificar

TOLERANCIA_GRADOS = 1


def ejecutar_secuencia(brazo: Brazo, pasos: list[dict]) -> None:
    for paso in pasos:
        accion = paso["accion"]
        if accion == "mover":
            brazo.mover_varias(paso["pose"])
        elif accion == "gripper":
            brazo.gripper(abrir=str(paso["valor"]).upper() == "OPEN")
        elif accion == "home":
            brazo.home()


# ---------------------------------------------------------------- automáticas
def prueba_conexion(ctx: Contexto) -> Informe:
    latencias_ms = [ctx.brazo.ping() * 1000 for _ in range(5)]
    info = parsear_info(ctx.brazo.comando("INFO"))
    limite = ctx.opcion("latencia_max_ms", 1000)
    verificar(info["articulaciones"] == "4", f"El firmware reporta {info['articulaciones']} articulaciones, se esperaban 4")
    verificar(max(latencias_ms) <= limite, f"Latencia máxima {max(latencias_ms):.0f} ms, el límite es {limite} ms")
    return Informe(
        f"Firmware {info['firmware']} v{info['version']}, latencia media {mean(latencias_ms):.1f} ms",
        {
            "version_firmware": info["version"],
            "latencia_media_ms": round(mean(latencias_ms), 2),
            "latencia_max_ms": round(max(latencias_ms), 2),
        },
    )


def prueba_limites(ctx: Contexto) -> Informe:
    """El firmware debe rechazar ángulos fuera del rango calibrado."""
    revisados = 0
    for art, lim in ctx.config.articulaciones.items():
        leidos = ctx.brazo.limites(art)
        verificar(
            leidos == (lim.min, lim.max, lim.home),
            f"{art}: el firmware tiene {leidos} y calibracion.json dice {(lim.min, lim.max, lim.home)}",
        )
        for fuera in (lim.min - 1, lim.max + 1):
            try:
                ctx.brazo.mover(art, fuera, esperar=False)
            except ErrorComando as e:
                verificar(e.codigo == "LIMIT", f"{art} {fuera}°: se esperaba ERR LIMIT y llegó {e.linea}")
            else:
                ctx.brazo.parar()
                raise FalloPrueba(f"{art}: el firmware aceptó {fuera}°, que está fuera de {lim.min}..{lim.max}")
            revisados += 1
    if ctx.brazo.sin_codo:
        raise FalloPrueba("El Arduino tiene un firmware anterior, sin el límite del codo: vuelve a subir eezybot_fw")
    codo, brazo, antebrazo = ctx.config.codo, ctx.config.articulaciones["BRAZO"], ctx.config.articulaciones["ANTEBRAZO"]
    verificar(ctx.brazo.codo() == (codo.min, codo.max), f"CODO: el firmware tiene {ctx.brazo.codo()} y calibracion.json dice {(codo.min, codo.max)}")
    for b, a in ((brazo.min, antebrazo.min), (brazo.max, antebrazo.max)):
        if codo.permite(b, a):
            continue
        try:
            ctx.brazo.mover_varias({"BRAZO": b, "ANTEBRAZO": a}, esperar=False)
        except ErrorComando as e:
            verificar(e.codigo == "LIMIT", f"BRAZO {b}° con ANTEBRAZO {a}°: se esperaba ERR LIMIT y llegó {e.linea}")
        else:
            ctx.brazo.parar()
            raise FalloPrueba(f"El firmware aceptó BRAZO {b}° con ANTEBRAZO {a}°, que chocan")
        revisados += 1
    return Informe(f"{revisados} posiciones fuera de rango rechazadas", {"rechazos": revisados})


def prueba_watchdog(ctx: Contexto) -> Informe:
    """Si la PC deja de enviar comandos, el firmware suelta los servos."""
    brazo = ctx.brazo
    espera_ms = 500
    brazo.watchdog(espera_ms)
    t0 = brazo.reloj.ahora()
    try:
        recibidos = brazo.escuchar(espera_ms / 1000 * 2.5)
        verificar("EVT WATCHDOG" in recibidos, f"No llegó EVT WATCHDOG tras {espera_ms * 2.5:.0f} ms sin comandos")
        reaccion_ms = (next(t for t, e in reversed(brazo.eventos) if e == "EVT WATCHDOG") - t0) * 1000
        verificar(brazo.estado().detenido, "Llegó EVT WATCHDOG pero el firmware no quedó detenido")
    finally:
        brazo.watchdog(0)
        brazo.habilitar()
    return Informe(f"Se detuvo solo a los {reaccion_ms:.0f} ms (configurado: {espera_ms} ms)", {"reaccion_ms": round(reaccion_ms)})


def prueba_parada(ctx: Contexto) -> Informe:
    """STOP a mitad de un movimiento: debe frenar al instante y bloquear movimientos."""
    brazo = ctx.brazo
    lim = ctx.config.articulaciones["BASE"]
    desde, hacia = lim.min, lim.max
    if hacia - desde < 20:
        raise PruebaOmitida("El rango de la BASE es muy corto para esta prueba")
    brazo.mover("BASE", desde)
    brazo.mover("BASE", hacia, ms=3000, esperar=False)
    brazo.reloj.dormir(0.8)
    t0 = brazo.reloj.ahora()
    brazo.parar()
    latencia_ms = (brazo.reloj.ahora() - t0) * 1000
    e1 = brazo.estado()
    brazo.reloj.dormir(0.3)
    e2 = brazo.estado()
    pos = e1.posiciones["BASE"]
    verificar(e1.detenido and not e1.moviendo, "Después de STOP el firmware no informa STOP 1 / MOV 0")
    verificar(desde < pos < hacia, f"La BASE quedó en {pos}°: debía frenar a mitad de camino entre {desde}° y {hacia}°")
    verificar(e2.posiciones == e1.posiciones, "La posición siguió cambiando después de STOP")
    try:
        brazo.mover("BASE", lim.home, esperar=False)
    except ErrorComando as e:
        verificar(e.codigo == "STOPPED", f"Con STOP activo se esperaba ERR STOPPED y llegó {e.linea}")
    else:
        raise FalloPrueba("El firmware aceptó un movimiento estando detenido")
    brazo.habilitar()
    verificar(not brazo.estado().detenido, "ENABLE no reactivó el brazo")
    ctx.confirmar("¿La base frenó en seco cuando se envió STOP?")
    return Informe(f"Frenó en {pos}° · respuesta en {latencia_ms:.0f} ms", {"latencia_stop_ms": round(latencia_ms, 1), "posicion_frenado": pos})


# ---------------------------------------------------------------- con operador
def _hacer_lugar(ctx: Contexto, art: str, destino: int) -> None:
    """Si `art` no puede llegar a `destino` por el codo, aparta antes la otra articulación."""
    if art not in ("BRAZO", "ANTEBRAZO"):
        return
    codo, otra = ctx.config.codo, "ANTEBRAZO" if art == "BRAZO" else "BRAZO"
    minimo, maximo = codo.rango_de(otra, destino)
    actual = ctx.brazo.estado().posiciones[otra]
    lugar = min(max(actual, minimo), maximo)
    if lugar != actual:
        ctx.brazo.mover(otra, lugar)


def prueba_recorrido(ctx: Contexto) -> Informe:
    """Cada articulación va a su mínimo, a su máximo y vuelve a home."""
    brazo = ctx.brazo
    tiempos = {}
    for art, lim in ctx.config.articulaciones.items():
        ctx.operador.avisar(f"Moviendo {art}: {lim.min}° → {lim.max}° → {lim.home}°")
        t0 = brazo.reloj.ahora()
        for destino in (lim.min, lim.max, lim.home):
            _hacer_lugar(ctx, art, destino)
            estado = brazo.mover(art, destino)
            pos = estado.posiciones[art]
            verificar(abs(pos - destino) <= TOLERANCIA_GRADOS, f"{art}: se pidió {destino}° y el firmware informa {pos}°")
        tiempos[f"{art.lower()}_s"] = round(brazo.reloj.ahora() - t0, 2)
        brazo.home()
        ctx.confirmar(f"¿{art} recorrió de {lim.min}° a {lim.max}° sin trabarse, golpear ni zumbar?")
    return Informe("4 articulaciones recorridas de mínimo a máximo", tiempos)


def prueba_gripper(ctx: Contexto) -> Informe:
    brazo = ctx.brazo
    lim = ctx.config.articulaciones["GRIPPER"]
    ciclos = int(ctx.opcion("gripper_ciclos", 20))
    for n in range(1, ciclos + 1):
        abierto = brazo.gripper(abrir=True).posiciones["GRIPPER"]
        verificar(abs(abierto - lim.max) <= TOLERANCIA_GRADOS, f"Ciclo {n}: el gripper abrió a {abierto}° en vez de {lim.max}°")
        cerrado = brazo.gripper(abrir=False).posiciones["GRIPPER"]
        verificar(abs(cerrado - lim.min) <= TOLERANCIA_GRADOS, f"Ciclo {n}: el gripper cerró a {cerrado}° en vez de {lim.min}°")
    ctx.confirmar(f"¿El gripper abrió y cerró bien las {ciclos} veces?")
    return Informe(f"{ciclos} ciclos de abrir y cerrar", {"ciclos": ciclos})


def prueba_pick_place(ctx: Contexto) -> Informe:
    pasos = ctx.config.secuencia_pick_place
    if not pasos:
        raise PruebaOmitida("No hay secuencia_pick_place en calibracion.json")
    ctx.operador.pausa("Pon un objeto liviano (una tapa o un dado) en el punto A")
    t0 = ctx.brazo.reloj.ahora()
    ejecutar_secuencia(ctx.brazo, pasos)
    duracion = ctx.brazo.reloj.ahora() - t0
    ctx.confirmar("¿El objeto llegó al punto B sin caerse?")
    return Informe(f"Secuencia de {len(pasos)} pasos en {duracion:.1f} s", {"pasos": len(pasos), "duracion_s": round(duracion, 2)})


def prueba_repetibilidad(ctx: Contexto) -> Informe:
    """Vuelve muchas veces a la misma pose; la persona mide el desvío en papel."""
    if not ctx.operador.interactivo:
        raise PruebaOmitida("Necesita a alguien que mida el desvío sobre papel milimetrado")
    brazo = ctx.brazo
    pose = ctx.opcion("repetibilidad_pose", {"BASE": 90})
    repeticiones = int(ctx.opcion("repetibilidad_repeticiones", 10))
    tolerancia = float(ctx.opcion("repetibilidad_tolerancia_mm", 3))
    base = ctx.config.articulaciones["BASE"]

    brazo.mover_varias(pose)
    ctx.operador.pausa("Pon papel milimetrado bajo el gripper y marca dónde está la punta")
    for n in range(repeticiones):
        # Se llega desde lados distintos para que se note el juego de los engranajes.
        desvio_base = 30 if n % 2 == 0 else -30
        destino_base = min(max(int(pose.get("BASE", base.home)) + desvio_base, base.min), base.max)
        brazo.home()
        brazo.mover("BASE", destino_base)
        brazo.mover_varias(pose)
    desvio = ctx.pedir_numero(f"Tras {repeticiones} regresos, ¿cuántos mm se alejó como máximo de la marca?")
    verificar(desvio is not None and desvio <= tolerancia, f"Desvío de {desvio} mm, la tolerancia es {tolerancia} mm")
    return Informe(f"Desvío máximo {desvio} mm en {repeticiones} regresos", {"desvio_mm": desvio, "repeticiones": repeticiones})


def prueba_resistencia(ctx: Contexto) -> Informe:
    """Repite la secuencia durante varios minutos y vigila reinicios y errores."""
    brazo = ctx.brazo
    minutos = float(ctx.opcion("resistencia_minutos", 15))
    pasos = ctx.config.secuencia_pick_place or [
        {"accion": "mover", "pose": ctx.opcion("repetibilidad_pose", {"BASE": 90})},
        {"accion": "home"},
    ]
    reinicios_antes = brazo.reinicios
    errores: list[str] = []
    latencias_ms: list[float] = []
    ciclos = 0
    fin = brazo.reloj.ahora() + minutos * 60
    proximo_aviso = 0.0
    while brazo.reloj.ahora() < fin and brazo.reinicios == reinicios_antes and len(errores) < 5:
        try:
            ejecutar_secuencia(brazo, pasos)
            latencias_ms.append(brazo.ping() * 1000)
            ciclos += 1
        except ErrorRobot as e:
            errores.append(str(e))
            if isinstance(e, SinRespuesta):
                brazo.conexion.descartar_entrada()
        if brazo.reloj.ahora() >= proximo_aviso:
            restante = max(0.0, (fin - brazo.reloj.ahora()) / 60)
            ctx.operador.avisar(f"Ciclo {ciclos} · faltan {restante:.1f} min")
            proximo_aviso = brazo.reloj.ahora() + 60

    reinicios = brazo.reinicios - reinicios_antes
    mediciones = {
        "minutos": minutos,
        "ciclos": ciclos,
        "errores": len(errores),
        "reinicios_arduino": reinicios,
        "latencia_max_ms": round(max(latencias_ms), 1) if latencias_ms else None,
    }
    if reinicios:
        brazo.aplicar_config()  # el reinicio borró los límites del firmware
        raise FalloPrueba(
            f"El Arduino se reinició solo tras {ciclos} ciclos. Suele ser una caída de voltaje: "
            "revisa la fuente de los servos, la tierra común y el capacitor",
            mediciones,
        )
    if errores:
        raise FalloPrueba(f"{len(errores)} errores de comunicación, el primero: {errores[0]}", mediciones)
    ctx.confirmar("Toca los servos: ¿están tibios y no calientes?")
    return Informe(f"{ciclos} ciclos en {minutos:g} min sin errores ni reinicios", mediciones)


PRUEBAS: list[Prueba] = [
    Prueba("conexion", "Conexión", "El firmware responde y la latencia es aceptable", prueba_conexion),
    Prueba("limites", "Límites de seguridad", "El firmware rechaza ángulos fuera del rango calibrado", prueba_limites),
    Prueba("watchdog", "Watchdog", "Si la PC se calla, el brazo se suelta solo", prueba_watchdog),
    Prueba("parada", "Parada de emergencia", "STOP frena a mitad de movimiento y bloquea el brazo", prueba_parada, True),
    Prueba("recorrido", "Recorrido por articulación", "Cada articulación va de su mínimo a su máximo", prueba_recorrido, True),
    Prueba("gripper", "Ciclos del gripper", "Abrir y cerrar varias veces seguidas", prueba_gripper, True),
    Prueba("pick_place", "Pick & place", "Secuencia completa de tomar y dejar un objeto", prueba_pick_place, True),
    Prueba("repetibilidad", "Repetibilidad", "Volver a la misma pose muchas veces", prueba_repetibilidad, True),
    Prueba("resistencia", "Resistencia", "Ciclos continuos vigilando reinicios y errores", prueba_resistencia, True),
]

POR_ID = {p.id: p for p in PRUEBAS}

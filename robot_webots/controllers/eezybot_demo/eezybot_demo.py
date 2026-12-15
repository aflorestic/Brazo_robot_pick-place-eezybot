"""Controlador del EEZYbotARM: cinematica inversa + demo (cubo entre dos pedestales) + modo manual.

Teclas (haz clic en la vista 3D primero):
  M           cambiar entre modo AUTOMATICO y MANUAL
  Flechas     manual: izquierda/derecha = girar base, arriba/abajo = alejar/acercar
  W / S       manual: subir / bajar
  O / C       manual: abrir / cerrar pinza
  H           manual: volver a la posicion inicial
  T           PRUEBA FINAL: lee objetivo.txt (x y z en mm), comprueba si es alcanzable,
              calcula la cinematica inversa y va hasta el con una trayectoria quintica
"""
import math
import os

from controller import Keyboard, Supervisor

import kinematica as K

robot = Supervisor()
DT = int(robot.getBasicTimeStep())
MODO_PRUEBA = os.environ.get("EEZY_PRUEBA") == "1"

NOMBRES = ["base", "hombro", "palanca", "codo", "triangulo", "biela_trasera",
           "biela_motriz", "biela_delantera", "muneca", "dedo_derecho", "dedo_izquierdo"]
MOT = {n: robot.getDevice(n) for n in NOMBRES}
for n in NOMBRES:
    robot.getDevice(n + "_sensor").enable(DT)

cubo = robot.getFromDef("CUBO")
teclado = robot.getKeyboard()
teclado.enable(DT)

# limites mecanicos aproximados del EEZYbotARM
ALFA_MIN, ALFA_MAX = math.radians(35), math.radians(125)
BETA_MIN, BETA_MAX = math.radians(-75), math.radians(35)
CODO_MIN, CODO_MAX = math.radians(-160), math.radians(-10)   # q3 = beta - alfa
YAW_MAX = math.radians(110)
APERTURA = math.radians(25)      # pinza abierta
CIERRE = math.radians(-3)        # objetivo al cerrar (aprieta contra el objeto)


def ik(rho, z):
    """Posicion del punto de agarre (rho hacia delante, z altura) -> (alfa, beta) o None."""
    fx, fz = rho - K.OFF_X - K.S_X, z - K.OFF_Z - K.S_Z
    d = math.hypot(fx, fz)
    if d > K.L1 + K.L2 - 1e-4 or d < abs(K.L1 - K.L2) + 0.01:
        return None
    c = math.acos((d * d + K.L1 ** 2 - K.L2 ** 2) / (2 * d * K.L1))
    alfa = math.atan2(fz, fx) + c
    beta = math.atan2(fz - K.L1 * math.sin(alfa), fx - K.L1 * math.cos(alfa))
    if not (ALFA_MIN <= alfa <= ALFA_MAX and BETA_MIN <= beta <= BETA_MAX and CODO_MIN <= beta - alfa <= CODO_MAX):
        return None
    return alfa, beta


def aplicar(yaw, alfa, beta, pinza):
    """Manda todos los motores; las bielas siguen a los paralelogramos del mecanismo real."""
    da, db = alfa - K.A0, beta - K.B0
    pos = {"base": yaw, "hombro": da, "palanca": db, "codo": db - da, "triangulo": -da,
           "biela_trasera": da, "biela_motriz": da - db, "biela_delantera": db, "muneca": -db,
           "dedo_derecho": -pinza, "dedo_izquierdo": pinza}
    for n, p in pos.items():
        MOT[n].setPosition(p)


def quintica(s):
    """Perfil quintico: posicion, velocidad y aceleracion nulas al inicio y al final."""
    return 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5


class Brazo:
    def __init__(self):
        self.yaw, self.rho, self.z, self.pinza = 0.0, 0.12, 0.10, APERTURA
        self.alfa, self.beta = ik(self.rho, self.z)
        aplicar(self.yaw, self.alfa, self.beta, self.pinza)

    def ir(self, yaw, rho, z, vel=0.10):
        """Mueve en linea recta (cilindrica) con perfil suave; devuelve un generador de pasos."""
        y0, r0, z0 = self.yaw, self.rho, self.z
        dist = math.hypot(math.hypot(r0 * (yaw - y0), rho - r0), z - z0)
        n = max(1, int(dist / vel / (DT / 1000)))
        for i in range(1, n + 1):
            s = i / n
            s = s * s * (3 - 2 * s)
            yy, rr, zz = y0 + (yaw - y0) * s, r0 + (rho - r0) * s, z0 + (z - z0) * s
            sol = ik(rr, zz)
            if sol:
                self.yaw, self.rho, self.z = yy, rr, zz
                self.alfa, self.beta = sol
                aplicar(self.yaw, self.alfa, self.beta, self.pinza)
            yield

    def ir_articular(self, yaw, alfa, beta, T):
        """Trayectoria en el espacio articular con perfil quintico de duracion T (s)."""
        q0 = (self.yaw, self.alfa, self.beta)
        n = max(1, int(T * 1000 / DT))
        for i in range(1, n + 1):
            s = quintica(i / n)
            self.yaw, self.alfa, self.beta = (q0[0] + (yaw - q0[0]) * s, q0[1] + (alfa - q0[1]) * s,
                                              q0[2] + (beta - q0[2]) * s)
            aplicar(self.yaw, self.alfa, self.beta, self.pinza)
            yield
        # deja rho/z coherentes con la postura final (para seguir con movimientos cartesianos)
        self.rho = K.L1 * math.cos(self.alfa) + K.L2 * math.cos(self.beta) + K.OFF_X + K.S_X
        self.z = K.S_Z + K.L1 * math.sin(self.alfa) + K.L2 * math.sin(self.beta) + K.OFF_Z

    def pinza_a(self, objetivo, t=0.6):
        self.pinza = objetivo
        aplicar(self.yaw, self.alfa, self.beta, self.pinza)
        yield from esperar(t)


FOTOS = os.environ.get("EEZY_FOTOS")


def foto(nombre):
    if FOTOS:
        robot.exportImage(os.path.join(FOTOS, nombre + ".jpg"), 90)


def esperar(t):
    for _ in range(int(t * 1000 / DT)):
        yield


def pos_cubo():
    return cubo.getPosition()


def estacion(i):
    yaw = K.YAW_EST[i]
    return yaw, K.R_EST, K.Z_CUBO


def punto_estacion(yaw):
    return (K.R_EST * math.cos(yaw) - K.AGARRE_Y * math.sin(yaw),
            K.R_EST * math.sin(yaw) + K.AGARRE_Y * math.cos(yaw))


def apuntar(x, y):
    """Punto (x, y) del mundo -> (giro de base, alcance) teniendo en cuenta el desfase lateral de la pinza."""
    d2 = x * x + y * y - K.AGARRE_Y ** 2
    rho = math.sqrt(max(d2, 1e-6))
    return math.atan2(y, x) - math.atan2(K.AGARRE_Y, rho), rho


def reponer_cubo():
    """Si el cubo se cae de los pedestales, se vuelve a colocar en A (como haria una persona)."""
    x, y = punto_estacion(K.YAW_EST[0])
    cubo.getField("translation").setSFVec3f([x, y, K.Z_CUBO])
    cubo.getField("rotation").setSFRotation([0, 0, 1, K.YAW_EST[0]])
    cubo.resetPhysics()


def ciclo_cubo(brazo, ciclo, resultados):
    """Recoge el cubo donde este (pedestal A o B) y lo lleva al otro pedestal."""
    nombre = "AB"
    # "vision": localizar el cubo y elegir la estacion mas cercana como origen
    pc = pos_cubo()
    if pc[2] < K.Z_CUBO - 0.01:
        print("  el cubo no esta en un pedestal: se repone en A")
        reponer_cubo()
        yield from esperar(0.5)
        pc = pos_cubo()
    dist = [math.hypot(pc[0] - punto_estacion(y)[0], pc[1] - punto_estacion(y)[1]) for y in K.YAW_EST]
    origen = 0 if dist[0] < dist[1] else 1
    destino = 1 - origen
    yo, ro = apuntar(pc[0], pc[1])
    zo = pc[2]
    yd, rd, zd = estacion(destino)
    print(f"[ciclo {ciclo}] recoger en {nombre[origen]} y dejar en {nombre[destino]}")
    yield from brazo.pinza_a(APERTURA, 0.3)
    yield from brazo.ir(yo, ro, zo + 0.04)
    yield from brazo.ir(yo, ro, zo, vel=0.04)
    yield from brazo.pinza_a(CIERRE, 0.8)
    foto(f"c{ciclo}_1_agarre")
    z_antes = pos_cubo()[2]
    yield from brazo.ir(yo, ro, zo + 0.045, vel=0.05)
    yield from esperar(0.3)
    levantado = pos_cubo()[2] - z_antes
    print(f"  cubo levantado {levantado * 1000:.1f} mm")
    yield from brazo.ir((yo + yd) / 2, (ro + rd) / 2, zd + 0.06)
    foto(f"c{ciclo}_2_transporte")
    yield from brazo.ir(yd, rd, zd + 0.045)
    yield from brazo.ir(yd, rd, zd + 0.002, vel=0.04)
    yield from brazo.pinza_a(APERTURA, 0.6)
    foto(f"c{ciclo}_3_entrega")
    yield from brazo.ir(yd, rd, zd + 0.04, vel=0.05)
    yield from esperar(0.5)
    p = pos_cubo()
    objetivo = punto_estacion(yd)
    error = math.hypot(p[0] - objetivo[0], p[1] - objetivo[1])
    ok = levantado > 0.03 and error < 0.01
    resultados.append(ok)
    print(f"  cubo entregado: error {error * 1000:.1f} mm -> {'OK' if ok else 'FALLO'}")
    yield from brazo.ir(0.0, 0.12, 0.10)
    yield from esperar(0.5)


def demo(brazo, resultados):
    ciclo = 0
    while True:
        ciclo += 1
        yield from ciclo_cubo(brazo, ciclo, resultados)


# --- medicion del punto de agarre (TCP) en la simulacion ---
pinza_solido = robot.getFromDef("PINZA")
OFF_PINZA = [K.OFF_X, 0.0, K.OFF_Z]      # el componente lateral se mide al arrancar (postura inicial)


def tcp_medido():
    p = pinza_solido.getPosition()
    R = pinza_solido.getOrientation()
    return [p[i] + R[3 * i] * OFF_PINZA[0] + R[3 * i + 1] * OFF_PINZA[1] + R[3 * i + 2] * OFF_PINZA[2]
            for i in range(3)]


def tcp_modelo(yaw, alfa, beta):
    r = K.L1 * math.cos(alfa) + K.L2 * math.cos(beta) + K.OFF_X + K.S_X
    z = K.S_Z + K.L1 * math.sin(alfa) + K.L2 * math.sin(beta) + K.OFF_Z
    return [r * math.cos(yaw) - K.AGARRE_Y * math.sin(yaw), r * math.sin(yaw) + K.AGARRE_Y * math.cos(yaw), z]


def leer_objetivo():
    """Objetivo de la prueba final: variable EEZY_OBJETIVO="x,y,z" o archivo objetivo.txt (mm)."""
    txt = os.environ.get("EEZY_OBJETIVO")
    if not txt:
        ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "objetivo.txt")
        with open(ruta, encoding="utf-8") as f:
            txt = next(l for l in f if l.strip() and not l.lstrip().startswith("#"))
    x, y, z = (float(v) / 1000 for v in txt.replace(",", " ").split()[:3])
    return x, y, z


def prueba_final(brazo, resultados):
    """Prueba del docente: posicion objetivo -> alcanzable? -> IK -> limites -> trayectoria -> ejecucion."""
    try:
        x, y, z = leer_objetivo()
    except Exception as e:
        print("  no se pudo leer el objetivo:", e)
        return
    print(f"[PRUEBA FINAL] objetivo: x={x * 1000:.1f} y={y * 1000:.1f} z={z * 1000:.1f} mm")
    yaw, rho = apuntar(x, y)
    if abs(yaw) > YAW_MAX:
        print(f"  NO alcanzable: la base tendria que girar {math.degrees(yaw):.1f} grados "
              f"(limite {math.degrees(YAW_MAX):.0f})")
        resultados.append(False)
        return
    fx, fz = rho - K.OFF_X - K.S_X, z - K.OFF_Z - K.S_Z
    d = math.hypot(fx, fz)
    if d > K.L1 + K.L2:
        print(f"  NO alcanzable: hace falta un alcance de {d * 1000:.1f} mm y el brazo llega a "
              f"{(K.L1 + K.L2) * 1000:.1f} mm")
        resultados.append(False)
        return
    sol = ik(rho, z)
    if not sol:
        print("  NO alcanzable: la solucion de la cinematica inversa viola los limites articulares")
        resultados.append(False)
        return
    alfa, beta = sol
    q = (math.degrees(yaw), math.degrees(alfa), math.degrees(beta - alfa))
    print("  alcanzable. Cinematica inversa: q1=%.2f  q2=%.2f  q3=%.2f grados (beta=%.2f)" % (*q, math.degrees(beta)))
    print("  limites: q1 en [-110, 110], q2 en [35, 125], q3 en [-160, -10], beta en [-75, 35] -> OK")
    T = max(1.5, 2.0 * max(abs(yaw - brazo.yaw), abs(alfa - brazo.alfa), abs(beta - brazo.beta)))
    print(f"  trayectoria quintica en el espacio articular, duracion {T:.2f} s")
    yield from brazo.ir_articular(yaw, alfa, beta, T)
    yield from esperar(0.8)
    m = tcp_medido()
    err = math.dist(m, (x, y, z))
    print("  TCP medido en Webots: x=%.1f y=%.1f z=%.1f mm -> error %.2f mm"
          % (m[0] * 1000, m[1] * 1000, m[2] * 1000, err * 1000))
    resultados.append(err < 0.003)


def validar(brazo, resultados):
    """Compara la cinematica directa con la posicion medida en Webots para varias configuraciones."""
    confs = [(0, 72, -5), (30, 60, -30), (-45, 90, 0), (60, 50, -60), (-90, 110, 20), (100, 64, -74),
             (15, 54, -50), (-30, 80, -20), (45, 40, -10), (0, 120, 30)]
    ruta = os.environ.get("EEZY_VALIDAR")
    filas = ["q1,q2,q3,beta,x_modelo,y_modelo,z_modelo,x_webots,y_webots,z_webots,error_mm"]
    for c in confs:
        yaw, alfa, beta = (math.radians(v) for v in c)
        yield from brazo.ir_articular(yaw, alfa, beta, 1.5)
        yield from esperar(1.0)
        mo, me = tcp_modelo(yaw, alfa, beta), tcp_medido()
        err = math.dist(mo, me) * 1000
        filas.append(",".join(f"{v:.3f}" for v in (c[0], c[1], c[2] - c[1], c[2], *(1000 * v for v in mo),
                                                  *(1000 * v for v in me), err)))
        print("  validar q1=%4d q2=%4d beta=%4d  modelo %s  webots %s  error %.2f mm" % (
            c[0], c[1], c[2], [round(v * 1000, 1) for v in mo], [round(v * 1000, 1) for v in me], err))
        resultados.append(err < 2.0)
    if ruta:
        open(ruta, "w").write("\n".join(filas) + "\n")


REGISTRO = os.environ.get("EEZY_LOG")
_log = []


def registrar(t):
    if REGISTRO:
        qs = [robot.getDevice(n + "_sensor").getValue() for n in ("base", "hombro", "codo")]
        m = tcp_medido()
        _log.append(f"{t:.3f},{brazo.yaw:.5f},{brazo.alfa:.5f},{brazo.beta:.5f},{qs[0]:.5f},{qs[1] + K.A0:.5f},"
                    f"{qs[2] + qs[1] + K.B0:.5f},{m[0]:.5f},{m[1]:.5f},{m[2]:.5f}")


def guardar_registro():
    if REGISTRO:
        open(REGISTRO, "w").write("t,q1_ref,alfa_ref,beta_ref,q1,alfa,beta,x,y,z\n" + "\n".join(_log) + "\n")


TECLA = [-1]


def manual(brazo):
    while True:
        tecla = TECLA[0]
        dy = dr = dz = 0.0
        paso = 0.0006
        if tecla == Keyboard.LEFT:
            dy = 0.01
        elif tecla == Keyboard.RIGHT:
            dy = -0.01
        elif tecla == Keyboard.UP:
            dr = paso
        elif tecla == Keyboard.DOWN:
            dr = -paso
        elif tecla == ord("W"):
            dz = paso
        elif tecla == ord("S"):
            dz = -paso
        elif tecla == ord("O"):
            brazo.pinza = APERTURA
        elif tecla == ord("C"):
            brazo.pinza = CIERRE
        elif tecla == ord("H"):
            yield from brazo.ir(0.0, 0.12, 0.10)
        elif tecla == ord("T"):
            yield from prueba_final(brazo, [])
        yaw = max(-YAW_MAX, min(YAW_MAX, brazo.yaw + dy))
        sol = ik(brazo.rho + dr, brazo.z + dz)
        if sol:
            brazo.yaw, brazo.rho, brazo.z = yaw, brazo.rho + dr, brazo.z + dz
            brazo.alfa, brazo.beta = sol
        else:
            brazo.yaw = yaw
        aplicar(brazo.yaw, brazo.alfa, brazo.beta, brazo.pinza)
        yield


brazo = Brazo()
resultados = []
print("EEZYbotARM listo. Modo AUTOMATICO (pulsa M para manual).")
if os.environ.get("EEZY_VALIDAR"):
    tarea = validar(brazo, resultados)
elif os.environ.get("EEZY_OBJETIVO"):
    tarea = prueba_final(brazo, resultados)
else:
    tarea = demo(brazo, resultados)
modo_auto = True
for _ in esperar(1.0):
    robot.step(DT)
OFF_PINZA[1] = K.AGARRE_Y - pinza_solido.getPosition()[1]   # postura inicial: base sin girar

while robot.step(DT) != -1:
    if not MODO_PRUEBA:
        tecla = TECLA[0] = teclado.getKey()
        if tecla == ord("M"):
            modo_auto = not modo_auto
            tarea = demo(brazo, resultados) if modo_auto else manual(brazo)
            print("Modo", "AUTOMATICO" if modo_auto else "MANUAL")
    try:
        next(tarea)
    except StopIteration:
        tarea = iter(lambda: None, 1)
        if MODO_PRUEBA and not os.environ.get("EEZY_CICLOS"):
            print("PRUEBA:", "EXITO" if resultados and all(resultados) else "FALLO", resultados)
            guardar_registro()
            robot.simulationQuit(0)
    registrar(robot.getTime())
    if MODO_PRUEBA and os.environ.get("EEZY_CICLOS") and len(resultados) >= int(os.environ["EEZY_CICLOS"]):
        print("PRUEBA:", "EXITO" if all(resultados) else "FALLO", resultados)
        guardar_registro()
        robot.simulationQuit(0 if all(resultados) else 1)

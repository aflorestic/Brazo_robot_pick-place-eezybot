"""Genera el mundo de Webots del EEZYbotARM a partir de las poses del ensamblaje de Onshape.

Uso:  python tools/generar_mundo.py
Crea worlds/eezybotarm.wbt y controllers/eezybot_demo/kinematica.py
"""
import json
import math
import os
import struct

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
POSES = json.load(open(os.path.join(AQUI, "poses_onshape.json")))


def cargar_stl(nombre):
    b = open(os.path.join(RAIZ, "meshes", nombre), "rb").read()
    n = struct.unpack("<I", b[80:84])[0]
    dt = np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")])
    return np.frombuffer(b[84:84 + 50 * n], dtype=dt)["v"].reshape(-1, 3).astype(float)


def pose(k):
    """Matriz 4x4 de la pieza k en mm (rotacion + traslacion)."""
    M = np.array(POSES[k], float).reshape(4, 4)
    M[:3, 3] *= 1000.0
    return M


# --- ajustes sobre las poses de Onshape: dedos bajo la placa, engranajes bajo los dedos ---
AJUSTE_Z = {"013": -5.6, "014": -5.6, "015": -5.5, "016": -7.5}
for k, dz in AJUSTE_Z.items():
    M = pose(k)
    M[2, 3] += dz
    M[:3, 3] /= 1000.0
    POSES[k] = M.flatten().tolist()


def punto(k, p_local):
    M = pose(k)
    return M[:3, :3] @ np.array(p_local, float) + M[:3, 3]


# --- puntos de articulacion (mm, mundo) ---
S = punto("004", [7.57, 0, 7.57])          # hombro
EL = punto("004", [87.54, 0, 5.07])        # codo
L = punto("002", [5.05, 6.56, 0])          # extremo palanca 002
E = punto("001", [50, 5.41, 47.63])        # oreja trasera de la torre
C = punto("006", [0, 52.68, 6.23])         # vertice C del triangulo
F = punto("005", [122.57, 7.57, 0])        # union 005 - pinza
PIV_D = punto("012", [20.56, 3.58, 0])     # pivote dedo derecho
PIV_I = punto("012", [20.56, 21.68, 0])    # pivote dedo izquierdo
EJE_BASE = np.array([0.0, 0.0, 35.5])      # eje de giro de la base (sobre la base 010)

# --- cuerpos: nombre, padre, ancla (mm), eje, piezas visuales, motor, masa (kg) ---
EJE_BRAZO = (0, -1, 0)   # angulo positivo = el brazo sube (de +X hacia +Z)
CUERPOS = [
    ("torreta", None, EJE_BASE, (0, 0, 1), ["011", "001", "009a", "009b"], "base", 0.060),
    ("brazo_principal", "torreta", S, EJE_BRAZO, ["004"], "hombro", 0.016),
    ("palanca", "torreta", S, EJE_BRAZO, ["002"], "palanca", 0.004),
    ("biela_trasera", "torreta", E, EJE_BRAZO, ["003b"], "biela_trasera", 0.004),
    ("biela_motriz", "palanca", L, EJE_BRAZO, ["003a"], "biela_motriz", 0.004),
    ("brazo_horizontal", "brazo_principal", EL, EJE_BRAZO, ["005"], "codo", 0.011),
    ("triangulo", "brazo_principal", EL, EJE_BRAZO, ["006"], "triangulo", 0.006),
    ("biela_delantera", "triangulo", C, EJE_BRAZO, ["003c"], "biela_delantera", 0.004),
    ("pinza", "brazo_horizontal", F, EJE_BRAZO, ["012"], "muneca", 0.020),
    ("dedo_derecho", "pinza", np.r_[PIV_D[:2], 115.0], (0, 0, 1), ["013", "015"], "dedo_derecho", 0.003),
    ("dedo_izquierdo", "pinza", np.r_[PIV_I[:2], 115.0], (0, 0, 1), ["014", "016"], "dedo_izquierdo", 0.003),
]
COLOR = {"001": "gris", "010": "azul", "011": "azul", "004": "azul", "005": "azul", "002": "azul",
         "003a": "naranja", "003b": "naranja", "003c": "naranja", "006": "azul", "009a": "gris",
         "009b": "gris", "012": "azul", "013": "celeste", "014": "celeste", "015": "gris", "016": "gris"}
RGB = {"azul": "0.1 0.45 0.9", "gris": "0.35 0.37 0.4", "naranja": "1 0.55 0.1", "celeste": "0.45 0.75 1"}


def eje_angulo(R):
    ang = math.acos(max(-1.0, min(1.0, (np.trace(R) - 1) / 2)))
    if ang < 1e-9:
        return (0, 0, 1, 0)
    if abs(ang - math.pi) < 1e-6:
        Mx = (R + np.eye(3)) / 2
        i = int(np.argmax(np.diag(Mx)))
        v = Mx[:, i] / math.sqrt(Mx[i, i])
        return (*v, ang)
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * math.sin(ang))
    return (*v, ang)


def f(x):
    return f"{x:.6g}"


def v3(p):
    return " ".join(f(x) for x in p)


def forma(k, ancla):
    """Transform + Shape de la pieza k relativa al ancla de su cuerpo (mundo, mm)."""
    M = pose(k)
    t = (M[:3, 3] - ancla) / 1000.0
    ax = eje_angulo(M[:3, :3])
    return (f"Transform {{ translation {v3(t)} rotation {v3(ax)} scale 0.001 0.001 0.001 "
            f"children [ Shape {{ appearance PBRAppearance {{ baseColor {RGB[COLOR[k]]} roughness 0.45 metalness 0 }} "
            f"geometry Mesh {{ url \"../meshes/eba_{k[:3]}.obj\" }} castShadows {"TRUE" if len(cargar_stl(f"eba_{k[:3]}.stl")) < 3 * 21845 else "FALSE"} }} ] }}")


def centro_masa(piezas, ancla):
    pts = []
    for k in piezas:
        v = cargar_stl(f"eba_{k[:3]}.stl")
        M = pose(k)
        pts.append(v @ M[:3, :3].T + M[:3, 3])
    return (np.vstack(pts).mean(0) - ancla) / 1000.0


def pad_dedo(k, ancla):
    """Caja de contacto en la punta del dedo (zona x 150..162 mm del mundo)."""
    v = cargar_stl(f"eba_{k}.stl")
    M = pose(k)
    w = v @ M[:3, :3].T + M[:3, 3]
    s = w[(w[:, 0] > 150) & (w[:, 0] < 162)]
    lo, hi = s.min(0), s.max(0)
    c = ((lo + hi) / 2 - ancla) / 1000.0
    d = (hi - lo) / 1000.0
    return (f"Pose {{ translation {v3(c)} children [ Box {{ size {v3(d)} }} ] }}"), lo, hi


ANG_AGARRE = math.radians(10)   # apertura de cada dedo cuando sujeta el cubo


def pad_agarre(nombre, ancla):
    """Almohadilla de contacto: paralela al eje X del brazo justo cuando el dedo sujeta el cubo,
    asi la fuerza de apriete no empuja el cubo hacia fuera (sin efecto cuna)."""
    lado = -1 if nombre == "dedo_derecho" else 1
    q = lado * ANG_AGARRE           # angulo del dedo al sujetar (derecho negativo, izquierdo positivo)
    esp = 4.0
    cy = AGARRE[1] + lado * (CUBO * 1000 / 2 + esp / 2)
    c_mundo = np.array([AGARRE[0], cy, AGARRE[2]]) - ancla
    Rz = np.array([[math.cos(-q), -math.sin(-q), 0], [math.sin(-q), math.cos(-q), 0], [0, 0, 1]])
    c = Rz @ c_mundo / 1000.0
    return (f"Pose {{ translation {v3(c)} rotation 0 0 1 {f(-q)} "
            f"children [ Box {{ size 0.012 {f(esp / 1000)} 0.009 }} ] }}")


def solido(i):
    nombre, padre, ancla, eje, piezas, motor, masa = CUERPOS[i]
    hijos = [forma(k, ancla) for k in piezas]
    for j, c in enumerate(CUERPOS):
        if c[1] == nombre:
            hijos.append(junta(j))
    bo = "NULL"
    extra = ""
    if nombre.startswith("dedo"):
        bo = pad_agarre(nombre, ancla)
        extra = ' contactMaterial "dedo"'
    cm = centro_masa(piezas, ancla)
    I = masa * 0.02 ** 2 / 6
    return (f"DEF {nombre.upper()} Solid {{ translation {v3(rel_padre(i))} name \"{nombre}\"{extra} "
            f"children [ {' '.join(hijos)} ] boundingObject {bo} "
            f"physics Physics {{ density -1 mass {f(masa)} centerOfMass [ {v3(cm)} ] "
            f"inertiaMatrix [ {f(I)} {f(I)} {f(I)}, 0 0 0 ] }} }}")


def ancla_de(nombre):
    if nombre is None:
        return np.zeros(3)
    return next(c[2] for c in CUERPOS if c[0] == nombre)


def rel_padre(i):
    return (np.array(CUERPOS[i][2], float) - ancla_de(CUERPOS[i][1])) / 1000.0


def junta(i):
    nombre, padre, ancla, eje, piezas, motor, masa = CUERPOS[i]
    torque = 0.08 if nombre.startswith("dedo") else 1.5
    vel = 3.0 if nombre.startswith("dedo") else 4.0
    pid = 10 if nombre.startswith("dedo") else 60   # ganancia P: menos retraso al seguir la trayectoria
    return (f"HingeJoint {{ jointParameters HingeJointParameters {{ axis {v3(eje)} anchor {v3(rel_padre(i))} }} "
            f"device [ RotationalMotor {{ name \"{motor}\" controlPID {pid} 0 0 maxVelocity {vel} maxTorque {torque} }} "
            f"PositionSensor {{ name \"{motor}_sensor\" }} ] endPoint {solido(i)} }}")


# --- cinematica para el controlador ---
def plano(p):
    return float(np.hypot(p[0], p[1])), float(p[2])


A0 = math.atan2(EL[2] - S[2], EL[0] - S[0])
B0 = math.atan2(F[2] - EL[2], F[0] - EL[0])
L1 = float(np.linalg.norm((EL - S)[[0, 2]]))
L2 = float(np.linalg.norm((F - EL)[[0, 2]]))
_, lo_d, hi_d = pad_dedo("013", ancla_de("dedo_derecho"))
_, lo_i, hi_i = pad_dedo("014", ancla_de("dedo_izquierdo"))
AGARRE = np.array([156.0, (PIV_D[1] + PIV_I[1]) / 2, (lo_d[2] + hi_d[2]) / 2])  # punto de agarre (mm)
OFF = AGARRE - F
CUBO = 0.012                     # ancho del cubo: las almohadillas de los dedos quedan paralelas al sujetarlo
# estaciones de recogida y entrega
R_EST = 0.150
Z_CUBO = 0.050
ESTACIONES = [(math.radians(15), "A"), (math.radians(-45), "B")]

kin = f'''"""Constantes cinematicas generadas por tools/generar_mundo.py (no editar a mano)."""
S_X = {S[0] / 1000:.6f}       # hombro: distancia horizontal al eje de la base (m)
S_Z = {S[2] / 1000:.6f}       # hombro: altura (m)
L1 = {L1 / 1000:.6f}          # brazo principal 004 (m)
L2 = {L2 / 1000:.6f}          # brazo horizontal 005 (m)
A0 = {A0:.6f}                 # angulo inicial del brazo principal (rad)
B0 = {B0:.6f}                 # angulo inicial del brazo horizontal (rad)
OFF_X = {OFF[0] / 1000:.6f}   # punto de agarre respecto a la union 005-pinza (m)
AGARRE_Y = {AGARRE[1] / 1000:.6f}  # desplazamiento lateral del punto de agarre (m)
R_EST = {R_EST}             # radio de las estaciones (m)
Z_CUBO = {Z_CUBO}            # altura del centro del cubo en las estaciones (m)
YAW_EST = [{", ".join(f"{e[0]:.6f}" for e in ESTACIONES)}]  # giro de la base de cada estacion (rad)
OFF_Z = {OFF[2] / 1000:.6f}
GAP_CERRADO = {(lo_i[1] - hi_d[1]) / 1000:.6f}  # separacion entre almohadillas con la pinza cerrada (m)
BRAZO_DEDO = {(AGARRE[0] - PIV_D[0]) / 1000:.6f}  # distancia pivote-punto de agarre (m)
CUBO = {CUBO}
'''
open(os.path.join(RAIZ, "controllers", "eezybot_demo", "kinematica.py"), "w").write(kin)


def ik(rho, z):
    fx, fz = rho - OFF[0] / 1000, z - OFF[2] / 1000
    dx, dz = fx - S[0] / 1000, fz - S[2] / 1000
    D = math.hypot(dx, dz)
    phi = math.atan2(dz, dx)
    c = math.acos((D * D + (L1 / 1000) ** 2 - (L2 / 1000) ** 2) / (2 * D * L1 / 1000))
    a = phi + c
    b = math.atan2(fz - (S[2] / 1000 + L1 / 1000 * math.sin(a)), fx - (S[0] / 1000 + L1 / 1000 * math.cos(a)))
    return a, b


# --- estaciones de recogida y entrega ---
for yaw, n in ESTACIONES:
    a, b = ik(R_EST, Z_CUBO)
    print(f"estacion {n}: alfa={math.degrees(a):.1f} beta={math.degrees(b):.1f}")


def estacion(yaw, n):
    lat = AGARRE[1] / 1000
    x = R_EST * math.cos(yaw) - lat * math.sin(yaw)
    y = R_EST * math.sin(yaw) + lat * math.cos(yaw)
    alto = Z_CUBO - CUBO / 2
    return (f"Solid {{ translation {f(x)} {f(y)} {f(alto / 2)} rotation 0 0 1 {f(yaw)} name \"pedestal_{n}\" "
            f"children [ Shape {{ appearance PBRAppearance {{ baseColor 0.85 0.85 0.8 roughness 0.6 metalness 0 }} "
            f"geometry Box {{ size 0.04 0.04 {f(alto)} }} }} ] boundingObject Box {{ size 0.04 0.04 {f(alto)} }} }}"), (x, y)


ped = [estacion(*e) for e in ESTACIONES]
xa, ya = ped[0][1]

# camara inicial: brazo y pedestales a la vista
VISTA_POS = np.array([0.36, -0.30, 0.28])
_d = np.array([0.05, -0.02, 0.05]) - VISTA_POS
_yaw, _pitch = math.atan2(_d[1], _d[0]), -math.atan2(_d[2], math.hypot(_d[0], _d[1]))
_Rz = np.array([[math.cos(_yaw), -math.sin(_yaw), 0], [math.sin(_yaw), math.cos(_yaw), 0], [0, 0, 1]])
_Ry = np.array([[math.cos(_pitch), 0, math.sin(_pitch)], [0, 1, 0], [-math.sin(_pitch), 0, math.cos(_pitch)]])
VISTA_ROT = eje_angulo(_Rz @ _Ry)
base = forma("010", np.zeros(3))
mundo = f'''#VRML_SIM R2025a utf8

EXTERNPROTO "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects/objects/backgrounds/protos/TexturedBackground.proto"
EXTERNPROTO "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects/objects/backgrounds/protos/TexturedBackgroundLight.proto"
EXTERNPROTO "https://raw.githubusercontent.com/cyberbotics/webots/R2025a/projects/objects/floors/protos/RectangleArena.proto"

WorldInfo {{
  info [ "EEZYbotARM MK1 (daGHIZmo, CC BY-NC) - recoger un cubo de un pedestal y dejarlo en el otro" ]
  title "EEZYbotARM"
  basicTimeStep 4
  contactProperties [
    ContactProperties {{ material1 "dedo" material2 "cubo" coulombFriction [ 4 ] softCFM 0.0001 }}
    ContactProperties {{ material2 "cubo" coulombFriction [ 0.8 ] }}
  ]
}}
Viewpoint {{
  orientation {v3(VISTA_ROT)}
  position {v3(VISTA_POS)}
}}
TexturedBackground {{ }}
TexturedBackgroundLight {{ }}
RectangleArena {{ floorSize 0.8 0.8 floorTileSize 0.2 0.2 wallHeight 0.05 }}
{ped[0][0]}
{ped[1][0]}
DEF CUBO Solid {{
  translation {f(xa)} {f(ya)} {f(Z_CUBO)}
  name "cubo"
  contactMaterial "cubo"
  children [ Shape {{ appearance PBRAppearance {{ baseColor 0.9 0.15 0.15 roughness 0.5 metalness 0 }} geometry Box {{ size {CUBO} {CUBO} {CUBO} }} }} ]
  boundingObject Box {{ size {CUBO} {CUBO} {CUBO} }}
  physics Physics {{ density -1 mass 0.008 }}
}}
Robot {{
  name "EEZYbotARM"
  controller "eezybot_demo"
  supervisor TRUE
  selfCollision FALSE
  children [
    {base}
    {junta(0)}
  ]
}}
'''
open(os.path.join(RAIZ, "worlds", "eezybotarm.wbt"), "w").write(mundo)
print("mundo generado:", os.path.join(RAIZ, "worlds", "eezybotarm.wbt"))
print("A0", math.degrees(A0), "B0", math.degrees(B0), "L1", L1, "L2", L2, "OFF", OFF, "gap", lo_i[1] - hi_d[1])

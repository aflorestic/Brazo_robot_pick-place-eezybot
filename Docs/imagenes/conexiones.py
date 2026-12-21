"""Dibuja el diagrama de conexiones del robot (SVG) y lo pasa a PNG con Chrome.
Uso: python conexiones.py CARPETA_SALIDA"""
import subprocess, sys
from pathlib import Path

SAL = Path(sys.argv[1]).resolve(); SAL.mkdir(parents=True, exist_ok=True)
W, H = 1640, 1040
Y0 = 70   # recorte de arriba
FUENTE = "'Helvetica Neue', Helvetica, Arial, sans-serif"

C = dict(fondo="#ffffff", tinta="#1f2933", gris="#7b8794", pcb_negro="#1c2127", pcb_azul="#1d4f91", pcb_morado="#3b3f8f",
         pin="#d9b44a", v5="#d64545", v3="#f0997a", gnd="#27313b", sda="#2f80ed", scl="#9b51e0",
         base="#2f6fd6", brazo="#e07b1f", ante="#2a9d5c", pinza="#d4a20f", bornera="#2e9e5b")

s = []
def a(x): s.append(x)

def texto(x, y, t, tam=15, peso=400, color=None, anc="middle", extra=""):
    a(f'<text x="{x}" y="{y}" font-size="{tam}" font-weight="{peso}" fill="{color or C["tinta"]}" '
      f'text-anchor="{anc}" dominant-baseline="central" {extra}>{t}</text>')

def cable(puntos, color, ancho=5, trazo=""):
    d = "M " + " L ".join(f"{x},{y}" for x, y in puntos)
    a(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{ancho + 6}" stroke-linejoin="round" stroke-linecap="round"/>')
    a(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{ancho}" stroke-linejoin="round" stroke-linecap="round" {trazo}/>')

def union(x, y, color):
    a(f'<circle cx="{x}" cy="{y}" r="7" fill="{color}" stroke="#fff" stroke-width="2.5"/>')

def placa(x, y, w, h, color, nombre, sub=None):
    a(f'<rect x="{x+4}" y="{y+6}" width="{w}" height="{h}" rx="14" fill="#000" opacity="0.10"/>')
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{color}"/>')
    for cx, cy in ((x+16, y+16), (x+w-16, y+16), (x+16, y+h-16), (x+w-16, y+h-16)):
        a(f'<circle cx="{cx}" cy="{cy}" r="6" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="2"/>')

def pin(x, y, nombre, lado, color_txt="#ffffff"):
    a(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="3" fill="{C["pin"]}" stroke="#8a6d1d" stroke-width="1.5"/>')
    dx = 14 if lado == "izq" else -14
    texto(x + dx, y, nombre, 14, 600, color_txt, "start" if lado == "izq" else "end", 'letter-spacing="0.5"')

# ---------------- cables primero (las placas tapan los extremos) ----------------
Y = dict(v3=160, gnd=215, sda=270, scl=325)          # filas compartidas NodeMCU - ADS1115
XN, XA = 400, 1010                                    # borde de la NodeMCU y del ADS1115
PCA = dict(x=780, y=560, w=500, h=250)
YP = dict(v3=605, gnd=650, sda=695, scl=740)          # pines del PCA9685
XV = dict(v3=700, gnd=660, sda=620, scl=580)          # bajadas hacia el PCA9685
for k in ("scl", "sda", "gnd", "v3"):
    cable([(XV[k], Y[k]), (XV[k], YP[k]), (PCA["x"], YP[k])], C[k])
for k in ("v3", "gnd", "sda", "scl"):
    cable([(XN, Y[k]), (XA, Y[k])], C[k])
for k in ("v3", "gnd", "sda", "scl"):
    union(XV[k], Y[k], C[k])
# ADDR del ADS1115 a GND
cable([(XA, 380), (985, 380), (985, Y["gnd"])], C["gnd"], 4)
union(985, Y["gnd"], C["gnd"])

# Fuente -> bornera del PCA9685, con el capacitor
YB = dict(vmas=880, vmenos=930)
XB = 900
cable([(330, YB["vmas"]), (XB - 20, YB["vmas"]), (XB - 20, PCA["y"] + PCA["h"] - 2)], C["v5"], 6)
cable([(330, YB["vmenos"]), (XB + 30, YB["vmenos"]), (XB + 30, PCA["y"] + PCA["h"] - 2)], C["gnd"], 6)
XC = 600
cable([(XC, YB["vmas"]), (XC, 896)], C["v5"], 4); cable([(XC, 916), (XC, YB["vmenos"])], C["gnd"], 4)
union(XC, YB["vmas"], C["v5"]); union(XC, YB["vmenos"], C["gnd"])

# Servos y realimentación
SERVOS = [("Base", "MG996R", C["base"], "A0", 0), ("Brazo", "MG90S", C["brazo"], "A1", 1),
          ("Antebrazo", "MG90S", C["ante"], "A2", 2), ("Pinza", "SG90", C["pinza"], None, 3)]
# posiciones de los servos: columna a la derecha del PCA9685
POS = [(1400, 560 + i * 125) for i in range(4)]
YCH = [PCA["y"] + 50 + i * 50 for i in range(4)]
YA = {"A0": 160, "A1": 215, "A2": 270, "A3": 325}
XAR = 1270                                           # borde derecho del ADS1115
for (nom, mod, col, ent, ch), (sx, sy), ych in zip(SERVOS, POS, YCH):
    cable([(PCA["x"] + PCA["w"], ych), (1310, ych), (1310, sy + 35), (sx - 75, sy + 35)], col, 6)
    if ent:
        xr = 1580 - ch * 25
        cable([(sx + 80, sy + 35), (xr, sy + 35), (xr, YA[ent]), (XAR, YA[ent])], col, 4, 'stroke-dasharray="10 8"')

# ---------------- placas ----------------
# NodeMCU
placa(120, 100, 280, 310, C["pcb_negro"], "NodeMCU")
a(f'<rect x="150" y="130" width="120" height="150" rx="8" fill="#c9ccd1" stroke="#9aa0a6" stroke-width="2"/>')
a(f'<rect x="96" y="300" width="34" height="40" rx="5" fill="#b8bcc2" stroke="#8a9096" stroke-width="2"/>')
texto(150, 340, "NodeMCU", 26, 700, "#ffffff", "start")
texto(150, 370, "ESP8266", 16, 500, "#aab2bd", "start")
for k, n in (("v3", "3V3"), ("gnd", "GND"), ("sda", "D2 · SDA"), ("scl", "D1 · SCL")):
    pin(XN, Y[k], n, "der")
texto(70, 320, "USB", 14, 600, C["gris"], "end")

# ADS1115
placa(XA, 110, 260, 300, C["pcb_morado"], "ADS1115")
for k, n in (("v3", "VDD"), ("gnd", "GND"), ("sda", "SDA"), ("scl", "SCL")):
    pin(XA, Y[k], n, "izq")
pin(XA, 380, "ADDR", "izq")
for e in ("A0", "A1", "A2", "A3"):
    pin(XAR, YA[e], e, "der")
a(f'<rect x="{XA+95}" y="235" width="70" height="70" rx="5" fill="#20234f"/>')
texto(XA + 130, 360, "ADS1115", 24, 700, "#ffffff")

# PCA9685
placa(PCA["x"], PCA["y"], PCA["w"], PCA["h"], C["pcb_azul"], "PCA9685")
for k, n in (("v3", "VCC"), ("gnd", "GND"), ("sda", "SDA"), ("scl", "SCL")):
    pin(PCA["x"], YP[k], n, "izq")
a(f'<rect x="{PCA["x"]+185}" y="{PCA["y"]+95}" width="80" height="80" rx="6" fill="#13325e"/>')
for i, ych in enumerate(YCH):
    xh = PCA["x"] + PCA["w"]
    for j, col in enumerate(("#3b3b3b", "#d64545", "#e8b931")):
        a(f'<rect x="{xh-60+j*16}" y="{ych-7}" width="14" height="14" rx="2" fill="{col}"/>')
    texto(xh - 72, ych, f"CH{i}", 14, 600, "#ffffff", "end")
# bornera
a(f'<rect x="{XB-45}" y="{PCA["y"]+PCA["h"]-46}" width="100" height="44" rx="5" fill="{C["bornera"]}" stroke="#1f6e3f" stroke-width="2"/>')
for xb, n in ((XB - 20, "V+"), (XB + 30, "GND")):
    a(f'<circle cx="{xb}" cy="{PCA["y"]+PCA["h"]-24}" r="10" fill="#d0d4d9" stroke="#8a9096" stroke-width="2"/>')
    texto(xb, PCA["y"] + PCA["h"] - 62, n, 13, 700, "#ffffff")
texto(PCA["x"] + 225, PCA["y"] + 50, "PCA9685", 26, 700, "#ffffff")

# Fuente
a(f'<rect x="114" y="836" width="220" height="140" rx="18" fill="#000" opacity="0.10"/>')
a(f'<rect x="110" y="830" width="220" height="140" rx="18" fill="#2b2f36"/>')
texto(215, 900, "Fuente 5 V", 22, 700, "#ffffff")
for yb, n in ((YB["vmas"], "+"), (YB["vmenos"], "−")):
    a(f'<circle cx="330" cy="{yb}" r="8" fill="#d0d4d9" stroke="#8a9096" stroke-width="2"/>')
    texto(316, yb, n, 18, 700, "#ffffff", "end")

# Capacitor (electrolítico)
a(f'<rect x="{XC-16}" y="893" width="32" height="26" rx="5" fill="#26292e"/>')
a(f'<rect x="{XC+6}" y="893" width="8" height="26" fill="#9aa0a6"/>')
texto(XC, 958, "470–1000 µF", 14, 600, C["tinta"])

# Servos
for (nom, mod, col, ent, ch), (sx, sy) in zip(SERVOS, POS):
    a(f'<rect x="{sx-63}" y="{sy+3}" width="140" height="70" rx="10" fill="#000" opacity="0.10"/>')
    a(f'<rect x="{sx-75}" y="{sy+24}" width="164" height="22" rx="6" fill="{col}"/>')
    a(f'<rect x="{sx-65}" y="{sy}" width="140" height="70" rx="10" fill="{col}"/>')
    a(f'<circle cx="{sx+50}" cy="{sy+35}" r="12" fill="#ffffff" fill-opacity="0.9"/>')
    a(f'<rect x="{sx+44}" y="{sy+8}" width="12" height="54" rx="6" fill="#ffffff" fill-opacity="0.9"/>')
    texto(sx - 15, sy + 25, nom, 17, 700, "#ffffff")
    texto(sx - 15, sy + 48, mod, 14, 600, "#ffffff", extra='fill-opacity="0.85"')

# Leyenda
LEY = [("v5", "5 V servos", ""), ("v3", "3,3 V", ""), ("gnd", "GND", ""), ("sda", "SDA", ""), ("scl", "SCL", ""),
       ("gris", "Potenciómetro", 'stroke-dasharray="10 8"')]
x0 = 380
for k, n, tr in LEY:
    a(f'<line x1="{x0}" y1="1005" x2="{x0+40}" y2="1005" stroke="{C[k]}" stroke-width="5" stroke-linecap="round" {tr}/>')
    texto(x0 + 52, 1005, n, 15, 500, C["tinta"], "start")
    x0 += 84 + len(n) * 9

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H-Y0}" viewBox="0 {Y0} {W} {H-Y0}" font-family="{FUENTE}">'
       f'<rect y="{Y0}" width="{W}" height="{H}" fill="{C["fondo"]}"/>' + "".join(x for x in s if 'font-size="1"' not in x) + "</svg>")
(SAL / "conexiones.svg").write_text(svg, encoding="utf-8")
html = SAL / "_conexiones.html"
html.write_text(f'<html><body style="margin:0">{svg}</body></html>', encoding="utf-8")
chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1.5",
                f"--window-size={W},{H-Y0}", f"--screenshot={SAL/'conexiones.png'}", html.as_uri()],
               check=True, capture_output=True)
html.unlink()
print("listo")

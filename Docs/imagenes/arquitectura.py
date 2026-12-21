"""Dibuja el diagrama de arquitectura del robot (SVG) y lo pasa a PNG con Chrome.
Mismo estilo que conexiones.py. Uso: python arquitectura.py CARPETA_SALIDA"""
import subprocess, sys
from pathlib import Path

SAL = Path(sys.argv[1]).resolve(); SAL.mkdir(parents=True, exist_ok=True)
W, H = 1540, 700
Y0 = 40
FUENTE = "'Helvetica Neue', Helvetica, Arial, sans-serif"
C = dict(tinta="#1f2933", gris="#7b8794", pcb_negro="#1c2127", pcb_azul="#1d4f91", pcb_morado="#3b3f8f",
         usb="#52606d", sda="#2f80ed", scl="#9b51e0", base="#2f6fd6", brazo="#e07b1f", ante="#2a9d5c", pinza="#d4a20f")
s = []
def a(x): s.append(x)

def texto(x, y, t, tam=15, peso=400, color=None, anc="middle", extra=""):
    a(f'<text x="{x}" y="{y}" font-size="{tam}" font-weight="{peso}" fill="{color or C["tinta"]}" '
      f'text-anchor="{anc}" dominant-baseline="central" {extra}>{t}</text>')

def cable(puntos, color, ancho=5, trazo=""):
    d = "M " + " L ".join(f"{x},{y}" for x, y in puntos)
    a(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{ancho + 6}" stroke-linejoin="round" stroke-linecap="round"/>')
    a(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{ancho}" stroke-linejoin="round" stroke-linecap="round" {trazo}/>')

def placa(x, y, w, h, color):
    a(f'<rect x="{x+4}" y="{y+6}" width="{w}" height="{h}" rx="14" fill="#000" opacity="0.10"/>')
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{color}"/>')
    for cx, cy in ((x+16, y+16), (x+w-16, y+16), (x+16, y+h-16), (x+w-16, y+h-16)):
        a(f'<circle cx="{cx}" cy="{cy}" r="6" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="2"/>')

def etiqueta(x, y, t):
    a(f'<rect x="{x - 9*len(t)/2 - 12}" y="{y-15}" width="{9*len(t) + 24}" height="30" rx="15" fill="#ffffff" stroke="#d9dee3" stroke-width="2"/>')
    texto(x, y, t, 14, 700, C["gris"], extra='letter-spacing="0.5"')

# ---------- cables ----------
cable([(320, 330), (430, 330)], C["usb"], 8)
for k, dy in (("sda", -7), ("scl", 7)):
    xv = 712 + dy
    cable([(650, 330 + dy), (xv, 330 + dy), (xv, 160 + dy), (780, 160 + dy)], C[k], 5)
    cable([(xv, 330 + dy), (xv, 500 + dy), (780, 500 + dy)], C[k], 5)

SERVOS = [("Base", "MG996R", C["base"]), ("Brazo", "MG90S", C["brazo"]),
          ("Antebrazo", "MG90S", C["ante"]), ("Pinza", "SG90", C["pinza"])]
CY = [105, 235, 365, 495]; XS = 1290
PIN = [100, 135, 170, 205]; XR = [1185, 1165, 1145, 1125]
for (n, m, col), cy, yp, xr in zip(SERVOS, CY, PIN, XR):
    cable([(1100, yp), (xr, yp), (xr, cy), (XS - 75, cy)], col, 6)
for i, (xo, yo, xa) in enumerate(((1470, 645, 840), (1445, 628, 880), (1420, 611, 920))):
    cable([(XS + 80, CY[i]), (xo, CY[i]), (xo, yo), (xa, yo), (xa, 590)], SERVOS[i][2], 4, 'stroke-dasharray="10 8"')

# ---------- computadora ----------
a('<rect x="84" y="246" width="220" height="140" rx="10" fill="#000" opacity="0.10"/>')
a('<rect x="80" y="240" width="220" height="140" rx="10" fill="#2b2f36"/>')
a('<rect x="94" y="254" width="192" height="112" rx="4" fill="#3a5f8f"/>')
a('<rect x="104" y="266" width="60" height="88" rx="3" fill="#ffffff" fill-opacity="0.18"/>')
for i, col in enumerate((C["base"], C["brazo"], C["ante"], C["pinza"])):
    a(f'<circle cx="{190 + i*24}" cy="340" r="8" fill="{col}"/>')
a('<path d="M 180 300 L 205 280 L 240 300" fill="none" stroke="#ffffff" stroke-opacity="0.8" stroke-width="5" stroke-linecap="round"/>')
a('<rect x="60" y="380" width="260" height="16" rx="6" fill="#4a5059"/>')
texto(190, 432, "Computadora", 22, 700)
texto(190, 460, "Interfaz web · Python", 15, 500, C["gris"])

# ---------- placas ----------
placa(430, 220, 220, 220, C["pcb_negro"])
a('<rect x="456" y="246" width="90" height="110" rx="8" fill="#c9ccd1" stroke="#9aa0a6" stroke-width="2"/>')
texto(456, 386, "NodeMCU", 24, 700, "#ffffff", "start")
texto(456, 414, "ESP8266 · PID", 15, 500, "#aab2bd", "start")

placa(780, 70, 320, 180, C["pcb_azul"])
a('<rect x="810" y="110" width="70" height="70" rx="6" fill="#13325e"/>')
texto(900, 145, "PCA9685", 24, 700, "#ffffff", "start")
for yp in PIN:
    for j, col in enumerate(("#3b3b3b", "#d64545", "#e8b931")):
        a(f'<rect x="{1040 + j*16}" y="{yp-7}" width="14" height="14" rx="2" fill="{col}"/>')

placa(780, 410, 320, 180, C["pcb_morado"])
a('<rect x="810" y="445" width="70" height="70" rx="6" fill="#20234f"/>')
texto(900, 480, "ADS1115", 24, 700, "#ffffff", "start")
for xa, n in ((840, "A0"), (880, "A1"), (920, "A2")):
    a(f'<rect x="{xa-7}" y="583" width="14" height="14" rx="3" fill="#d9b44a" stroke="#8a6d1d" stroke-width="1.5"/>')
    texto(xa, 563, n, 13, 700, "#ffffff")

for (n, m, col), cy in zip(SERVOS, CY):
    sy = cy - 35
    a(f'<rect x="{XS-63}" y="{sy+3}" width="140" height="70" rx="10" fill="#000" opacity="0.10"/>')
    a(f'<rect x="{XS-75}" y="{sy+24}" width="164" height="22" rx="6" fill="{col}"/>')
    a(f'<rect x="{XS-65}" y="{sy}" width="140" height="70" rx="10" fill="{col}"/>')
    a(f'<circle cx="{XS+50}" cy="{cy}" r="12" fill="#ffffff" fill-opacity="0.9"/>')
    a(f'<rect x="{XS+44}" y="{sy+8}" width="12" height="54" rx="6" fill="#ffffff" fill-opacity="0.9"/>')
    texto(XS - 15, cy - 10, n, 17, 700, "#ffffff")
    texto(XS - 15, cy + 13, m, 14, 600, "#ffffff", extra='fill-opacity="0.85"')

# ---------- etiquetas de los enlaces ----------
etiqueta(375, 300, "USB")
etiqueta(712, 415, "I²C")
etiqueta(1155, 300, "PWM")
etiqueta(1230, 645, "Potenciómetros")

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H-Y0}" viewBox="0 {Y0} {W} {H-Y0}" font-family="{FUENTE}">'
       f'<rect y="{Y0}" width="{W}" height="{H}" fill="#ffffff"/>' + "".join(s) + "</svg>")
(SAL / "arquitectura.svg").write_text(svg, encoding="utf-8")
html = SAL / "_arquitectura.html"
html.write_text(f'<html><body style="margin:0">{svg}</body></html>', encoding="utf-8")
chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1.5",
                f"--window-size={W},{H-Y0}", f"--screenshot={SAL/'arquitectura.png'}", html.as_uri()],
               check=True, capture_output=True)
html.unlink()
print("listo")

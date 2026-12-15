"""Convierte meshes/*.stl en meshes/*.obj con vertices compartidos.

El STL repite cada vertice en cada triangulo (Webots avisa con mas de 100'000 vertices).
El OBJ comparte vertices y lleva normales suavizadas solo entre caras a menos de 30 grados,
asi las superficies curvas se ven lisas y los cantos siguen marcados.
Uso:  python tools/stl_a_obj.py
"""
import glob
import os
import struct

import numpy as np

ANGULO = np.cos(np.radians(30))
CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "meshes")

for ruta in sorted(glob.glob(os.path.join(CARPETA, "*.stl"))):
    b = open(ruta, "rb").read()
    n = struct.unpack("<I", b[80:84])[0]
    tri = np.frombuffer(b[84:84 + 50 * n], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))["v"]
    tri = tri.reshape(-1, 3, 3).astype(float)
    pts, idx = np.unique(np.round(tri.reshape(-1, 3), 4), axis=0, return_inverse=True)
    idx = idx.reshape(-1, 3)
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(fn, axis=1)
    ok = area > 1e-12
    idx, fn, area = idx[ok], fn[ok], area[ok]
    fu = fn / area[:, None]
    # caras que tocan cada vertice
    caras_de = [[] for _ in range(len(pts))]
    for f, (a, b2, c) in enumerate(idx):
        caras_de[a].append(f)
        caras_de[b2].append(f)
        caras_de[c].append(f)
    normales, clave = [], {}
    caras_obj = []
    for f, esquinas in enumerate(idx):
        fila = []
        for v in esquinas:
            vecinas = np.array(caras_de[v])
            sim = vecinas[(fu[vecinas] @ fu[f]) > ANGULO]
            nv = fn[sim].sum(0)
            nv /= np.linalg.norm(nv)
            k = (v, *np.round(nv, 3))
            if k not in clave:
                clave[k] = len(normales)
                normales.append((v, nv))
            fila.append(clave[k])
        caras_obj.append(fila)
    # cada par (vertice, normal) es un vertice del OBJ
    salida = os.path.splitext(ruta)[0] + ".obj"
    with open(salida, "w") as o:
        o.write(f"# {os.path.basename(ruta)} convertido por tools/stl_a_obj.py\n")
        for v, nv in normales:
            o.write("v {:.4f} {:.4f} {:.4f}\n".format(*pts[v]))
        for v, nv in normales:
            o.write("vn {:.4f} {:.4f} {:.4f}\n".format(*nv))
        for a, b2, c in caras_obj:
            o.write(f"f {a + 1}//{a + 1} {b2 + 1}//{b2 + 1} {c + 1}//{c + 1}\n")
    print(f"{os.path.basename(salida)}: {len(normales)} vertices (STL: {3 * n})")

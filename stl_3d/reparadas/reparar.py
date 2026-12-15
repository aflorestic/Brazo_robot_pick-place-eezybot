"""Repara STL binarios: suelda vertices casi duplicados, quita triangulos degenerados/duplicados,
comprueba que la malla quede cerrada y bien orientada, y escribe un STL binario limpio."""
import sys, struct, numpy as np
from scipy.spatial import cKDTree
DT = np.dtype([('n','<3f4'),('v','<9f4'),('a','<u2')])

def leer(p):
    b = open(p,'rb').read(); n = struct.unpack('<I', b[80:84])[0]
    return np.frombuffer(b[84:84+50*n], DT)['v'].reshape(-1,3).astype(np.float64)

def soldar(v, tol):
    u, inv = np.unique(v, axis=0, return_inverse=True)
    par = np.arange(len(u))
    def raiz(i):
        while par[i] != i:
            par[i] = par[par[i]]; i = par[i]
        return i
    for i, j in cKDTree(u).query_pairs(tol):
        a, b = raiz(i), raiz(j)
        if a != b: par[max(a,b)] = min(a,b)
    r = np.array([raiz(i) for i in range(len(u))])
    ids, nuevo = np.unique(r, return_inverse=True)
    return u[ids], nuevo[inv.ravel()].reshape(-1,3)

def aristas(F):
    E = np.vstack([F[:,[0,1]], F[:,[1,2]], F[:,[2,0]]])
    s = np.sort(E, axis=1)
    _, c = np.unique(s, axis=0, return_counts=True)
    _, cd = np.unique(E, axis=0, return_counts=True)   # aristas dirigidas repetidas = orientacion mala
    return int((c==1).sum()), int((c>2).sum()), int((cd>1).sum())

def limpiar(v, F, area_min=1e-9):
    F = F[(F[:,0]!=F[:,1]) & (F[:,1]!=F[:,2]) & (F[:,0]!=F[:,2])]
    T = v[F]; area = np.linalg.norm(np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]), axis=1)/2
    F = F[area > area_min]
    s = np.sort(F, axis=1); _, idx, c = np.unique(s, axis=0, return_index=True, return_counts=True)
    unicos = np.zeros(len(F), bool); unicos[idx[c==1]] = True     # pares duplicados: se eliminan ambos
    return F[unicos]

def volumen(v, F):
    T = v[F]; return np.einsum('ij,ij->i', T[:,0], np.cross(T[:,1], T[:,2])).sum()/6

def escribir(p, v, F, nombre):
    T = v[F]; nrm = np.cross(T[:,1]-T[:,0], T[:,2]-T[:,0]); nrm /= np.linalg.norm(nrm, axis=1)[:,None]
    a = np.zeros(len(F), DT); a['n'] = nrm; a['v'] = T.reshape(-1,9)
    with open(p,'wb') as f:
        f.write(nombre.encode()[:80].ljust(80, b' ')); f.write(struct.pack('<I', len(F))); f.write(a.tobytes())

def reparar(entrada, salida, tol=1e-3):
    v0 = leer(entrada); n0 = len(v0)//3
    u, inv = np.unique(v0, axis=0, return_inverse=True)
    antes = aristas(inv.reshape(-1,3))
    v, Fs = soldar(v0, tol); F = limpiar(v, Fs)
    if aristas(F) != (0, 0, 0):                 # quitar astillas abrio la malla: se conservan
        F = limpiar(v, Fs, area_min=-1)
    if volumen(v, F) < 0: F = F[:, ::-1]
    despues = aristas(F)
    escribir(salida, v, F, "EEZYbotARM reparado")
    return dict(tri_antes=n0, tri_despues=len(F), antes=antes, despues=despues, vol_cm3=round(volumen(v,F)/1000,3))

if __name__ == '__main__':
    print(reparar(sys.argv[1], sys.argv[2]))

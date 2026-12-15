"""Comprobaciones del modelo dinámico del laboratorio (dinamica/)."""
import numpy as np
import pytest

pytest.importorskip("numpy")
from dinamica.modelo import Brazo, Q_REPOSO, tcp_dh  # noqa: E402
from dinamica.piezas import leer_stl, propiedades_malla, DATOS  # noqa: E402
from dinamica.trayectoria import picos_teoricos, quintica  # noqa: E402


@pytest.fixture(scope="module")
def brazo():
    return Brazo()


def test_malla_cubo_inercia_exacta():
    # cubo de lado 2 centrado en el origen: V = 8, I = V(4+4)/12
    v = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    caras = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tri = np.array([[v[a], v[b], v[c]] for a, b, c, d in caras] + [[v[a], v[c], v[d]] for a, b, c, d in caras])
    vol, c, i = propiedades_malla(tri)
    assert vol == pytest.approx(8)
    assert np.allclose(c, 0)
    assert np.allclose(i, np.eye(3) * 8 * 8 / 12)


def test_volumen_pieza_coincide_con_cad():
    vol, _, _ = propiedades_malla(leer_stl(DATOS / "piezas" / "eba_004.stl") / 10.0)
    assert vol == pytest.approx(13.06, abs=0.02)  # cm³, medidas_piezas.csv de robot_2


def test_cinematica_igual_a_dh(brazo):
    rng = np.random.default_rng(0)
    for _ in range(20):
        q = np.array([rng.uniform(-1.5, 1.5), rng.uniform(0.7, 2.1), rng.uniform(-1.2, 0.5), 0.1])
        assert np.allclose(brazo.tcp(q), tcp_dh(q), atol=1e-6)


def test_M_simetrica_definida_positiva_y_tau_igual_G(brazo):
    M = brazo.M(Q_REPOSO)
    assert np.allclose(M, M.T)
    assert np.linalg.eigvalsh(M).min() > 0
    assert np.allclose(brazo.tau(Q_REPOSO, np.zeros(4), np.zeros(4)), brazo.G(Q_REPOSO))


def test_G_es_gradiente_de_la_energia_potencial(brazo):
    h = 1e-6
    q = np.radians([20, 80, -20, 5])
    dP = [(brazo.energia_potencial(q + e) - brazo.energia_potencial(q - e)) / (2 * h) for e in np.eye(4) * h]
    assert np.allclose(dP, brazo.G(q), atol=1e-8)


def test_Mpunto_menos_2C_antisimetrica(brazo):
    q, qd = np.radians([10, 70, -10, 5]), np.array([0.5, -1.0, 0.8, 0.3])
    N = np.einsum("ijk,k->ij", brazo.dM(q), qd) - 2 * brazo.C(q, qd)
    assert np.allclose(N, -N.T, atol=1e-9)


def test_quintica_condiciones_de_borde_y_picos():
    t = np.linspace(0, 2, 2001)
    q, qd, qdd = quintica([0, 10], [90, -20], 2.0, t)
    assert np.allclose(q[0], [0, 10]) and np.allclose(q[-1], [90, -20])
    assert np.allclose(qd[[0, -1]], 0) and np.allclose(qdd[[0, -1]], 0)
    v, a = picos_teoricos([0, 10], [90, -20], 2.0)
    assert np.allclose(np.abs(qd).max(0), v, rtol=1e-4)
    assert np.allclose(np.abs(qdd).max(0), a, rtol=1e-3)

"""Piezas comunes del banco de pruebas: resultados, operador y ejecutor."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from ..brazo import Brazo
from ..config import Config
from ..protocolo import ErrorRobot


class Veredicto(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    OMITIDA = "OMITIDA"
    ERROR = "ERROR"


class FalloPrueba(Exception):
    """La prueba terminó y el robot no cumplió el criterio."""

    def __init__(self, mensaje: str, mediciones: dict | None = None):
        super().__init__(mensaje)
        self.mediciones = mediciones or {}


class PruebaOmitida(Exception):
    """La prueba no se puede hacer en estas condiciones."""


class Cancelada(Exception):
    """Alguien detuvo la corrida (Ctrl+C, botón Cancelar o parada de emergencia)."""


def verificar(condicion: bool, mensaje: str) -> None:
    if not condicion:
        raise FalloPrueba(mensaje)


@dataclass
class Informe:
    """Lo que devuelve cada prueba cuando aprueba."""
    detalle: str = ""
    mediciones: dict = field(default_factory=dict)


@dataclass
class Resultado:
    id: str
    nombre: str
    veredicto: Veredicto
    duracion_s: float
    detalle: str
    mediciones: dict
    confirmado: bool | None  # None = nadie lo revisó a la vista


# ---------------------------------------------------------------- operador
class Operador:
    """La persona frente al robot. La versión base no responde (modo automático).

    La futura interfaz gráfica implementará esta misma clase con ventanas.
    """
    interactivo = False

    def avisar(self, mensaje: str) -> None:
        pass

    def pausa(self, mensaje: str) -> None:
        """Espera a que la persona esté lista."""

    def confirmar(self, pregunta: str) -> bool | None:
        """True/False según lo que vio la persona; None si no hay nadie."""
        return None

    def pedir_numero(self, pregunta: str) -> float | None:
        return None


class OperadorConsola(Operador):
    interactivo = True

    def avisar(self, mensaje: str) -> None:
        print(f"   {mensaje}")

    def pausa(self, mensaje: str) -> None:
        input(f"   [pausa] {mensaje} (Enter para seguir) ")

    def confirmar(self, pregunta: str) -> bool | None:
        while True:
            r = input(f"   [?] {pregunta} [s/n] ").strip().lower()
            if r in ("s", "si", "sí", "y"):
                return True
            if r in ("n", "no"):
                return False

    def pedir_numero(self, pregunta: str) -> float | None:
        while True:
            r = input(f"   [?] {pregunta} ").strip().replace(",", ".")
            try:
                return float(r)
            except ValueError:
                print("      Escribe un número, por ejemplo 2.5")


class OperadorAutomatico(Operador):
    """Sin persona: las pruebas que necesitan ojos quedan sin confirmar."""

    def __init__(self, mostrar: Callable[[str], None] | None = None):
        self._mostrar = mostrar

    def avisar(self, mensaje: str) -> None:
        if self._mostrar:
            self._mostrar(f"   {mensaje}")


# ---------------------------------------------------------------- contexto
@dataclass
class Contexto:
    brazo: Brazo
    config: Config
    operador: Operador
    opciones: dict = field(default_factory=dict)
    respuestas: list = field(default_factory=list)

    def confirmar(self, pregunta: str) -> bool | None:
        """Pide confirmación visual. Un 'no' hace fallar la prueba."""
        r = self.operador.confirmar(pregunta)
        self.respuestas.append(r)
        if r is False:
            raise FalloPrueba(f"El operador respondió que no: {pregunta}")
        return r

    def pedir_numero(self, pregunta: str) -> float | None:
        """Pide una medición a la persona; medir también cuenta como revisar a la vista."""
        r = self.operador.pedir_numero(pregunta)
        self.respuestas.append(True if r is not None else None)
        return r

    @property
    def confirmado(self) -> bool | None:
        """True si la persona confirmó todo lo que se le preguntó."""
        if self.respuestas and all(r is True for r in self.respuestas):
            return True
        return False if False in self.respuestas else None

    def opcion(self, clave: str, defecto):
        """Primero las opciones de la línea de comandos, luego calibracion.json."""
        if self.opciones.get(clave) is not None:
            return self.opciones[clave]
        return self.config.prueba(clave, defecto)


@dataclass(frozen=True)
class Prueba:
    id: str
    nombre: str
    descripcion: str
    funcion: Callable[[Contexto], Informe]
    requiere_operador: bool = False


# ---------------------------------------------------------------- ejecutor
def preparar(brazo: Brazo) -> None:
    """Deja el brazo listo antes de cada prueba: sin watchdog, habilitado y en home."""
    brazo.watchdog(0)
    if brazo.estado().detenido:
        brazo.habilitar()
    brazo.home()


def ejecutar(
    pruebas: list[Prueba],
    ctx: Contexto,
    al_empezar: Callable[[Prueba], None] | None = None,
    al_terminar: Callable[[Resultado], None] | None = None,
    debe_parar: Callable[[], bool] | None = None,
) -> list[Resultado]:
    resultados: list[Resultado] = []
    reloj = ctx.brazo.reloj
    for prueba in pruebas:
        if debe_parar and debe_parar():
            break
        if al_empezar:
            al_empezar(prueba)
        ctx.respuestas = []
        t0 = reloj.ahora()
        informe = Informe()
        interrumpida = False
        try:
            preparar(ctx.brazo)
            informe = prueba.funcion(ctx) or Informe()
            veredicto, detalle = Veredicto.PASS, informe.detalle
            if prueba.requiere_operador and ctx.confirmado is None:
                detalle = (detalle + " · " if detalle else "") + "sin confirmación visual"
        except FalloPrueba as e:
            veredicto, detalle = Veredicto.FAIL, str(e)
            informe = Informe(mediciones=e.mediciones)
        except PruebaOmitida as e:
            veredicto, detalle = Veredicto.OMITIDA, str(e)
        except ErrorRobot as e:
            veredicto, detalle = Veredicto.ERROR, str(e)
        except (KeyboardInterrupt, Cancelada):
            veredicto, detalle = Veredicto.ERROR, "Corrida cancelada"
            interrumpida = True
            try:
                ctx.brazo.parar()
            except ErrorRobot:
                pass
        if veredicto is not Veredicto.PASS and debe_parar and debe_parar():
            # Lo que falló fue consecuencia de cancelar o de la parada de emergencia, no del robot.
            veredicto, detalle, interrumpida = Veredicto.ERROR, "Cancelada (parada de emergencia o botón Cancelar)", True
        resultado = Resultado(
            id=prueba.id,
            nombre=prueba.nombre,
            veredicto=veredicto,
            duracion_s=round(reloj.ahora() - t0, 3),
            detalle=detalle,
            mediciones=informe.mediciones,
            confirmado=ctx.confirmado if prueba.requiere_operador else None,
        )
        resultados.append(resultado)
        if al_terminar:
            al_terminar(resultado)
        if interrumpida:
            break
    else:
        try:
            ctx.brazo.home()
        except ErrorRobot:
            pass
    return resultados

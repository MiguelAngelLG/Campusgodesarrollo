"""Motor de inferencia al estilo Prolog, escrito en Python.

Conserva el modelo que enseña el curso con Prolog:

- hechos:   ('categoria', 15, 'tecnologia')               ≈ categoria(15, tecnologia).
- reglas:   cabeza :- cuerpo, con variables (Var('P'))   ≈ recomendable(U, P) :- impulsa(U, P), ...
- consulta: encadenamiento hacia atrás con unificación y backtracking: los hechos y las cláusulas
  se prueban en orden y las metas de izquierda a derecha; al fallar, se deshace la ligadura y se
  prueba la siguiente opción.
- traza:    modelo de 4 puertos de Prolog (CALL, EXIT, REDO, FAIL), que es el árbol de búsqueda.

El motor no sabe nada de Campus Go: el conocimiento está en base_conocimiento.py.
Ver docs/recomendador/MOTOR.md.
"""
import itertools
from dataclasses import dataclass, field

LIMITE_TRAZA = 20_000


class Var:
    """Variable lógica (en Prolog se escriben con mayúscula)."""
    _ids = itertools.count()

    __slots__ = ('nombre', 'id')

    def __init__(self, nombre):
        self.nombre = nombre
        self.id = next(Var._ids)

    def __repr__(self):
        return self.nombre


def variables(nombres):
    """variables('U P C') → (Var('U'), Var('P'), Var('C'))"""
    return tuple(Var(n) for n in nombres.split())


ANONIMA = '_'  # en una regla, '_' es una variable nueva cada vez (como en Prolog)


@dataclass
class Clausula:
    cabeza: tuple
    cuerpo: list
    regla: str = ''  # ID de la regla de producción (R10, R17…)


@dataclass
class Evento:
    puerto: str      # CALL, EXIT, REDO, FAIL o REGLA
    profundidad: int
    meta: str
    regla: str = ''


@dataclass
class Motor:
    hechos: dict = field(default_factory=dict)    # (predicado, aridad) → lista de tuplas de argumentos
    clausulas: dict = field(default_factory=dict)  # (predicado, aridad) → lista de Clausula
    traza: list = None                             # lista de Evento si se pide trazar

    # ---------- Base de conocimiento y memoria de trabajo ----------

    def hecho(self, predicado, *args):
        self.hechos.setdefault((predicado, len(args)), []).append(args)

    def regla(self, cabeza, *cuerpo, regla=''):
        self.clausulas.setdefault((cabeza[0], len(cabeza) - 1), []).append(Clausula(cabeza, list(cuerpo), regla))

    # ---------- Consultas ----------

    def consultar(self, *metas, trazar=False):
        """Generador de soluciones: cada una es un dict {nombre de variable: valor}."""
        self.traza = [] if trazar else None
        metas = [_anonimas(meta) for meta in metas]
        nombres = {}
        for meta in metas:
            _recolectar_variables(meta, nombres)
        for sustitucion in self._probar(list(metas), {}, 0):
            yield {nombre: _resolver_completo(var, sustitucion) for nombre, var in nombres.items()}

    def todas(self, *metas):
        return list(self.consultar(*metas))

    def se_cumple(self, *metas):
        return next(self.consultar(*metas), None) is not None

    # ---------- Resolución (encadenamiento hacia atrás) ----------

    def _probar(self, metas, s, prof):
        if not metas:
            yield s
            return
        for s2 in self._probar_meta(metas[0], s, prof):
            yield from self._probar(metas[1:], s2, prof)

    def _probar_meta(self, meta, s, prof):
        self._evento('CALL', prof, meta, s)
        for s2 in self._alternativas(meta, s, prof):
            self._evento('EXIT', prof, meta, s2)
            yield s2
            self._evento('REDO', prof, meta, s)
        self._evento('FAIL', prof, meta, s)

    def _alternativas(self, meta, s, prof):
        nombre = meta[0]
        integrado = INTEGRADOS.get(nombre)
        if integrado:
            yield from integrado(self, meta, s, prof)
            return

        clave = (nombre, len(meta) - 1)
        for args in self.hechos.get(clave, ()):
            s2 = unificar(meta[1:], args, s)
            if s2 is not None:
                yield s2

        for clausula in self.clausulas.get(clave, ()):
            cabeza, cuerpo = _renombrar(clausula)
            s2 = unificar(meta, cabeza, s)
            if s2 is None:
                continue
            if clausula.regla:
                self._evento('REGLA', prof + 1, meta, s2, clausula.regla)
            yield from self._probar(cuerpo, s2, prof + 1)

    def _evento(self, puerto, prof, meta, s, regla=''):
        if self.traza is not None and len(self.traza) < LIMITE_TRAZA:
            self.traza.append(Evento(puerto, prof, formatear(meta, s), regla))


# ---------- Unificación ----------

def _resolver(t, s):
    while isinstance(t, Var) and t in s:
        t = s[t]
    return t


def _resolver_completo(t, s):
    t = _resolver(t, s)
    if isinstance(t, tuple):
        return tuple(_resolver_completo(x, s) for x in t)
    return t


def unificar(a, b, s):
    a, b = _resolver(a, s), _resolver(b, s)
    if a is b:
        return s
    if isinstance(a, Var):
        return {**s, a: b}
    if isinstance(b, Var):
        return {**s, b: a}
    if isinstance(a, tuple) and isinstance(b, tuple):
        if len(a) != len(b):
            return None
        for x, y in zip(a, b):
            s = unificar(x, y, s)
            if s is None:
                return None
        return s
    return s if a == b else None


def _anonimas(t):
    """Cada '_' de una consulta es una variable distinta que no se reporta."""
    if t == ANONIMA:
        return Var('_')
    if isinstance(t, tuple):
        return tuple(_anonimas(x) for x in t)
    return t


def _recolectar_variables(t, nombres):
    if isinstance(t, Var):
        if t.nombre != ANONIMA:
            nombres.setdefault(t.nombre, t)
    elif isinstance(t, tuple):
        for x in t:
            _recolectar_variables(x, nombres)


def _renombrar(clausula):
    """Copia la cláusula con variables nuevas, para que dos usos no compartan ligaduras."""
    nuevas = {}

    def copiar(t):
        if t == ANONIMA:
            return Var('_')
        if isinstance(t, Var):
            if t not in nuevas:
                nuevas[t] = Var(t.nombre)
            return nuevas[t]
        if isinstance(t, tuple):
            return tuple(copiar(x) for x in t)
        return t

    return copiar(clausula.cabeza), [copiar(m) for m in clausula.cuerpo]


def formatear(t, s=None):
    """Escribe una meta como Prolog: categoria(15, tecnologia)."""
    s = s or {}
    t = _resolver(t, s)
    if isinstance(t, Var):
        return t.nombre
    if isinstance(t, tuple) and t and isinstance(t[0], str):
        if t[0] in OPERADORES and len(t) == 3:
            return f'{formatear(t[1], s)} {t[0]} {formatear(t[2], s)}'
        return f'{t[0]}({", ".join(formatear(x, s) for x in t[1:])})'
    return str(t)


# ---------- Predicados integrados ----------

def _evaluar(t, s):
    t = _resolver(t, s)
    if isinstance(t, tuple) and t and t[0] in ARITMETICA:
        return ARITMETICA[t[0]](_evaluar(t[1], s), _evaluar(t[2], s))
    if isinstance(t, Var):
        raise ValueError(f'Variable sin valor en una comparación: {t}')
    return t


ARITMETICA = {
    '*': lambda a, b: a * b,
    '+': lambda a, b: a + b,
    '-': lambda a, b: a - b,
}

COMPARACIONES = {
    '>': lambda a, b: a > b,
    '>=': lambda a, b: a >= b,
    '<': lambda a, b: a < b,
    '=<': lambda a, b: a <= b,
    '=:=': lambda a, b: a == b,
}

OPERADORES = set(COMPARACIONES) | {'=', '\\='}


def _comparar(motor, meta, s, prof):
    if COMPARACIONES[meta[0]](_evaluar(meta[1], s), _evaluar(meta[2], s)):
        yield s


def _igual(motor, meta, s, prof):
    s2 = unificar(meta[1], meta[2], s)
    if s2 is not None:
        yield s2


def _distinto(motor, meta, s, prof):
    if unificar(meta[1], meta[2], s) is None:
        yield s


def _no(motor, meta, s, prof):
    """Negación por falla: no(Meta) se cumple si Meta no tiene ninguna solución."""
    if next(motor._probar([meta[1]], s, prof + 1), None) is None:
        yield s


def _contar(motor, meta, s, prof):
    """contar(N, Meta): N es el número de soluciones de Meta (como length + findall)."""
    total = sum(1 for _ in motor._probar([meta[2]], s, prof + 1))
    s2 = unificar(meta[1], total, s)
    if s2 is not None:
        yield s2


INTEGRADOS = {
    **{op: _comparar for op in COMPARACIONES},
    '=': _igual,
    '\\=': _distinto,
    'no': _no,
    'contar': _contar,
}

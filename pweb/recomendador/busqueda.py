"""Búsqueda heurística A* sobre la red semántica (Bratko, cap. 12; Russell y Norvig, cap. 3).

Problema: encontrar los productos "más cercanos" al estudiante en la red semántica, es decir, las
rutas de menor costo Tú → … → producto que terminen en un producto que el motor no veta.

Grafo (las aristas salen de la memoria de trabajo):
    Tú → categoría C              costo 1 − P(compra | C)               (Bayes con Laplace, R16)
    Tú → producto favorito P      costo 0.2                             (interés explícito, R07)
    categoría C → producto P      costo 1 − 0.5 × popularidad(P) / max  (lo popular está más cerca)
    producto P → producto Q       costo 0.4                             (comprados juntos, R13)

Meta: un nodo producto aprobado por el motor (sin vetos R17, R18, R19, R21; R25 solo con carrito). Los productos vetados se
pueden atravesar (por ejemplo, llegar a un complemento a través de un producto agotado), pero no
son meta.

Heurística h(n):
    h(producto) = 0
    h(categoría C) = el costo mínimo de C a cualquiera de sus productos
    h(Tú) = 0
Es **admisible** (nunca sobreestima el costo real que falta: desde una categoría hay que cruzar
al menos una arista categoría → producto) y **consistente** (h(n) ≤ costo(n, m) + h(m)). Con eso,
A* saca las metas de la frontera en orden de costo real: la primera meta es la ruta óptima, la
segunda es la siguiente mejor, y así.
"""
import heapq
import itertools
import math
from dataclasses import dataclass, field

from recomendador.experto import preparar, probabilidad_bayes
from recomendador.base_conocimiento import CATEGORIAS
from recomendador.motor import variables
from recomendador.perfil import NOMBRES_CATEGORIA

COSTO_FAVORITO = 0.2
COSTO_JUNTOS = 0.4
PESO_POPULARIDAD = 0.5

P, Q = variables('P Q')
INICIO = ('tu', None)


@dataclass
class Grafo:
    aristas: dict = field(default_factory=dict)     # nodo → lista de (vecino, costo)
    heuristica: dict = field(default_factory=dict)  # nodo → h(n)
    metas: set = field(default_factory=set)         # nodos producto aprobados
    nombres: dict = field(default_factory=dict)     # nodo → texto para mostrar

    def agregar(self, origen, destino, costo):
        self.aristas.setdefault(origen, []).append((destino, round(costo, 4)))

    def h(self, nodo):
        return self.heuristica.get(nodo, 0.0)

    def nombre(self, nodo):
        return self.nombres.get(nodo, str(nodo[1]))


@dataclass
class Ruta:
    nodos: list
    costo: float

    @property
    def producto_id(self):
        return self.nodos[-1][1]


@dataclass
class Expansion:
    orden: int
    nodo: tuple
    g: float
    h: float
    abiertos: int     # tamaño de la frontera después de expandir
    es_meta: bool


@dataclass
class ResultadoBusqueda:
    rutas: list
    expansiones: list
    total_nodos: int


def construir_grafo(usuario_id):
    """Arma el grafo desde la memoria de trabajo y los vetos del motor."""
    motor, memoria = preparar(usuario_id)
    grafo = Grafo()
    grafo.nombres[INICIO] = 'Tú'

    max_popularidad = max(memoria.popularidad.values(), default=0) or 1
    costo_a_producto = {}
    for producto_id, datos in memoria.productos.items():
        nodo = ('producto', producto_id)
        grafo.nombres[nodo] = datos['nombre']
        categoria = datos['categoria'] or 'otros'
        costo = 1 - PESO_POPULARIDAD * memoria.popularidad[producto_id] / max_popularidad
        grafo.agregar(('categoria', categoria), nodo, costo)
        costo_a_producto.setdefault(categoria, []).append(costo)
        if not motor.se_cumple(('vetado', usuario_id, producto_id, '_')):
            grafo.metas.add(nodo)

    for categoria in CATEGORIAS:
        nodo = ('categoria', categoria)
        grafo.nombres[nodo] = NOMBRES_CATEGORIA.get(categoria, categoria)
        grafo.agregar(INICIO, nodo, 1 - probabilidad_bayes(memoria.perfil, categoria))
        grafo.heuristica[nodo] = min(costo_a_producto.get(categoria, [math.inf]))

    for s in motor.consultar(('favorito', usuario_id, P)):
        if s['P'] in memoria.productos:
            grafo.agregar(INICIO, ('producto', s['P']), COSTO_FAVORITO)
    for s in motor.consultar(('comprados_juntos', P, Q)):
        grafo.agregar(('producto', s['P']), ('producto', s['Q']), COSTO_JUNTOS)
    return grafo


def a_estrella(grafo, k=5, inicio=INICIO):
    """Devuelve las k rutas de menor costo a metas distintas, en orden, con la traza de expansiones."""
    contador = itertools.count()
    abiertos = [(grafo.h(inicio), next(contador), inicio, 0.0, [inicio])]
    mejor_g = {inicio: 0.0}
    cerrados = set()
    rutas, expansiones = [], []

    while abiertos and len(rutas) < k:
        f, _, nodo, g, camino = heapq.heappop(abiertos)
        if nodo in cerrados:
            continue  # ya se expandió por un camino mejor
        cerrados.add(nodo)
        es_meta = nodo in grafo.metas
        if es_meta:
            rutas.append(Ruta(camino, round(g, 4)))
        for vecino, costo in grafo.aristas.get(nodo, ()):
            g2 = g + costo
            if vecino not in cerrados and g2 < mejor_g.get(vecino, math.inf):
                mejor_g[vecino] = g2
                heapq.heappush(abiertos, (g2 + grafo.h(vecino), next(contador), vecino, g2, camino + [vecino]))
        expansiones.append(Expansion(len(expansiones) + 1, nodo, round(g, 4), round(grafo.h(nodo), 4),
                                     len(abiertos), es_meta))

    total = len({INICIO} | set(grafo.aristas) | {v for vs in grafo.aristas.values() for v, _ in vs})
    return ResultadoBusqueda(rutas, expansiones, total)


def buscar(usuario_id, k=5):
    grafo = construir_grafo(usuario_id)
    return grafo, a_estrella(grafo, k)

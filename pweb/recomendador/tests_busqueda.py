"""Pruebas de la búsqueda A* sobre la red semántica."""
import heapq
import math
from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from proyectof.tests import PASSWORD, crear_usuario, sql
from recomendador.busqueda import INICIO, Grafo, a_estrella, construir_grafo


def costo_real_a_meta(grafo, origen):
    """Dijkstra: costo mínimo real desde origen hasta cualquier meta (para verificar la heurística)."""
    distancias, frontera = {origen: 0.0}, [(0.0, 0, origen)]
    contador = 1
    while frontera:
        d, _, nodo = heapq.heappop(frontera)
        if nodo in grafo.metas:
            return d
        if d > distancias.get(nodo, math.inf):
            continue
        for vecino, costo in grafo.aristas.get(nodo, ()):
            if d + costo < distancias.get(vecino, math.inf):
                distancias[vecino] = d + costo
                heapq.heappush(frontera, (d + costo, contador, vecino))
                contador += 1
    return math.inf


def grafo_de_ejemplo():
    """Tú → tecnología (0.6) → cables (0.5) / gpu (0.9); Tú → comida (0.9) → pizza (0.6);
    Tú → favorito agotado (0.2) → mouse (0.4, comprados juntos). El agotado no es meta."""
    g = Grafo()
    tec, com = ('categoria', 'tecnologia'), ('categoria', 'comida')
    cables, gpu, pizza, agotado, mouse = (('producto', i) for i in (1, 2, 3, 4, 5))
    g.agregar(INICIO, tec, 0.6)
    g.agregar(INICIO, com, 0.9)
    g.agregar(INICIO, agotado, 0.2)
    g.agregar(tec, cables, 0.5)
    g.agregar(tec, gpu, 0.9)
    g.agregar(tec, agotado, 0.5)
    g.agregar(com, pizza, 0.6)
    g.agregar(agotado, mouse, 0.4)
    g.heuristica = {tec: 0.5, com: 0.6}
    g.metas = {cables, gpu, pizza, mouse}
    return g


class AEstrellaTests(SimpleTestCase):

    def test_rutas_optimas_en_orden(self):
        resultado = a_estrella(grafo_de_ejemplo(), k=4)
        self.assertEqual([(r.producto_id, r.costo) for r in resultado.rutas],
                         [(5, 0.6), (1, 1.1), (2, 1.5), (3, 1.5)])
        # El mouse se alcanza pasando por un producto agotado (vetado): se atraviesa, pero no es meta.
        self.assertEqual(resultado.rutas[0].nodos, [INICIO, ('producto', 4), ('producto', 5)])

    def test_heuristica_admisible_y_consistente(self):
        g = grafo_de_ejemplo()
        for nodo in [INICIO, ('categoria', 'tecnologia'), ('categoria', 'comida')]:
            self.assertLessEqual(g.h(nodo), costo_real_a_meta(g, nodo))
        for nodo, vecinos in g.aristas.items():
            for vecino, costo in vecinos:
                self.assertLessEqual(g.h(nodo), costo + g.h(vecino) + 1e-9)

    def test_la_heuristica_ahorra_expansiones(self):
        con_h = a_estrella(grafo_de_ejemplo(), k=1)
        sin_h = grafo_de_ejemplo()
        sin_h.heuristica = {}                                      # h = 0: búsqueda de costo uniforme
        self.assertLessEqual(len(con_h.expansiones), len(a_estrella(sin_h, k=1).expansiones))
        self.assertEqual(con_h.rutas[0].costo, a_estrella(sin_h, k=1).rutas[0].costo)


class BusquedaConBaseTests(TestCase):

    def setUp(self):
        self.ana = crear_usuario('ana@test.com', nombre='Ana Lopez')
        self.luis = crear_usuario('luis@test.com', rol='vendedor', nombre='Luis Diaz')
        self.cables = self.producto('Cables Ethernet', 'tecnologia')
        self.mouse = self.producto('Mouse', 'tecnologia')
        self.agotado = self.producto('Teclado', 'tecnologia', inventario=0)
        self.pizza = self.producto('Pizza', 'comida')
        for fecha in ['2026-05-14 08:00:00', '2026-05-15 08:00:00']:
            sql("INSERT INTO compra_realizada (comprador_id, vendedor_id, nombre, categoria, precio_pagado, cantidad, fecha) "
                "VALUES (%s, %s, 'Cables Ethernet', 'tecnologia', 250, 1, %s)", [self.ana, self.luis, fecha])
        sql("INSERT INTO favoritos (usuario_id, producto_id) VALUES (%s, %s)", [self.ana, self.agotado])

    def producto(self, nombre, categoria, inventario=5):
        return sql(
            "INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
            "VALUES (%s, %s, 100, %s, %s, 'disponible', 1)", [self.luis, nombre, categoria, inventario])

    def test_grafo_real_heuristica_admisible(self):
        grafo = construir_grafo(self.ana)
        self.assertNotIn(('producto', self.agotado), grafo.metas)    # R17
        self.assertNotIn(('producto', self.cables), grafo.metas)     # R21: ya los compró
        for nodo in grafo.heuristica:
            self.assertLessEqual(grafo.h(nodo), costo_real_a_meta(grafo, nodo) + 1e-9)
        rutas = a_estrella(grafo, k=3).rutas
        self.assertEqual(rutas[0].producto_id, self.mouse)           # su categoría, sin lo ya comprado
        self.assertEqual([r.costo for r in rutas], sorted(r.costo for r in rutas))

    def test_comando_y_pagina(self):
        salida = StringIO()
        call_command('astar', str(self.ana), '--traza', stdout=salida)
        self.assertIn('Rutas de menor costo', salida.getvalue())
        self.assertIn('Tú → 💻 Tecnología → Mouse', salida.getvalue())

        self.client.post(reverse('login'), {'email': 'ana@test.com', 'password': PASSWORD})
        respuesta = self.client.get(reverse('para_ti'))
        self.assertContains(respuesta, 'Rutas más cortas en la red semántica (A*)')
        self.assertContains(respuesta, 'nodos expandidos')

"""Pruebas del motor de inferencia, de la base de conocimiento y del sistema experto."""
import re
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from proyectof.tests import crear_usuario, sql
from recomendador.base_conocimiento import REGLAS, cargar_conocimiento
from recomendador.experto import Recomendacion, inferir, por_que_no, repartir
from recomendador.memoria import franja_de
from recomendador.motor import Motor, variables

X, Y, Z, P, R, D, C = variables('X Y Z P R D C')


def familia_simpson():
    """El ejemplo del curso (simpson familia-prolog), para probar el motor por sí solo."""
    m = Motor()
    for padre, hijo in [('abraham', 'homer'), ('homer', 'bart'), ('homer', 'lisa'), ('homer', 'maggie')]:
        m.hecho('padre', padre, hijo)
    for madre, hijo in [('marge', 'bart'), ('marge', 'lisa'), ('marge', 'maggie')]:
        m.hecho('madre', madre, hijo)
    m.regla(('progenitor', X, Y), ('padre', X, Y))
    m.regla(('progenitor', X, Y), ('madre', X, Y))
    m.regla(('hermano', X, Y), ('progenitor', Z, X), ('progenitor', Z, Y), ('\\=', X, Y))
    m.regla(('abuelo', X, Y), ('progenitor', X, Z), ('progenitor', Z, Y))
    return m


class MotorTests(SimpleTestCase):

    def test_backtracking_como_prolog(self):
        m = familia_simpson()
        # Igual que en el material del curso: 4 respuestas (lisa y maggie por Homer y por Marge).
        hermanos = [s['Y'] for s in m.consultar(('hermano', 'bart', Y))]
        self.assertEqual(hermanos, ['lisa', 'maggie', 'lisa', 'maggie'])
        self.assertEqual([s['X'] for s in m.consultar(('abuelo', X, 'bart'))], ['abraham'])

    def test_negacion_y_contar(self):
        m = familia_simpson()
        m.regla(('sin_hijos', X), ('padre', '_', X), ('no', ('padre', X, '_')))
        self.assertEqual(sorted(s['X'] for s in m.consultar(('sin_hijos', X))), ['bart', 'lisa', 'maggie'])
        self.assertEqual(m.todas(('contar', X, ('padre', 'homer', '_'))), [{'X': 3}])
        self.assertTrue(m.se_cumple(('>', ('*', 2, 3), 5)))
        self.assertFalse(m.se_cumple(('abuelo', 'homer', 'abraham')))

    def test_traza_de_cuatro_puertos(self):
        m = familia_simpson()
        list(m.consultar(('abuelo', X, 'bart'), trazar=True))
        puertos = {e.puerto for e in m.traza}
        self.assertEqual(puertos, {'CALL', 'EXIT', 'REDO', 'FAIL'})
        self.assertEqual(m.traza[0].meta, 'abuelo(X, bart)')


def motor_con_conocimiento():
    m = Motor()
    cargar_conocimiento(m)
    return m


def producto(m, id, categoria, precio=100, inventario=3, estado='disponible', activo=1, vendedor=99):
    m.hecho('categoria', id, categoria)
    m.hecho('precio', id, Decimal(precio))
    m.hecho('inventario', id, inventario)
    m.hecho('estado', id, estado)
    m.hecho('activo', id, activo)
    m.hecho('vendedor', id, vendedor)


class BaseConocimientoTests(SimpleTestCase):

    def recomendados(self, m, u=1):
        return {(s['P'], s['R']) for s in m.consultar(('recomendable', u, P, R, D))}

    def test_tabla_completa_y_reglas_usadas_existen(self):
        self.assertEqual(sorted(REGLAS), [f'R{i:02d}' for i in range(1, 26)])
        codigo = Path(__file__).with_name('base_conocimiento.py').read_text(encoding='utf-8')
        for regla in set(re.findall(r"regla='(R\d\d)'", codigo)):
            self.assertIn(regla, REGLAS)
        self.assertEqual(REGLAS['R10'].explicar('Tecnología'), 'La mayoría de tus compras son de Tecnología')

    def test_r10_y_vetos_r17_r18_r19(self):
        m = motor_con_conocimiento()
        m.hecho('dominante', 1, 'tecnologia')
        producto(m, 10, 'tecnologia')
        producto(m, 11, 'tecnologia', inventario=0)       # R17
        producto(m, 12, 'tecnologia', activo=0)           # R17
        producto(m, 13, 'tecnologia')
        m.hecho('nombre_prueba', 13)                      # R18
        producto(m, 14, 'tecnologia', vendedor=1)         # R19: es suyo
        producto(m, 15, 'comida')                         # otra categoría: nadie lo impulsa
        self.assertEqual(self.recomendados(m), {(10, 'R10')})
        self.assertEqual({s['R'] for s in m.consultar(('vetado', 1, 14, R))}, {'R19'})

    def test_r23_habito_de_horario_depende_de_la_hora(self):
        m = motor_con_conocimiento()
        producto(m, 50, 'comida')                         # café: 2 veces en la mañana
        producto(m, 51, 'comida')                         # burrito: 1 vez en la mañana (no es hábito)
        producto(m, 52, 'tecnologia')                     # tecnología: no es de consumo
        for compra, p in [(1, 50), (2, 50), (3, 51), (4, 52), (5, 52)]:
            m.hecho('compra_franja', 1, compra, p, 'mañana')
        m.hecho('franja_actual', 'mañana')
        self.assertEqual({s['P'] for s in m.consultar(('habito_horario', 1, P, 'mañana'))}, {50})
        self.assertEqual(self.recomendados(m), {(50, 'R23')})
        m2 = motor_con_conocimiento()                     # misma memoria, otra hora: R23 no aplica
        producto(m2, 50, 'comida')
        m2.hecho('compra_franja', 1, 1, 50, 'mañana')
        m2.hecho('compra_franja', 1, 2, 50, 'mañana')
        m2.hecho('franja_actual', 'tarde')
        self.assertEqual(self.recomendados(m2), set())

    def test_r24_complemento_del_carrito_y_r25_veto(self):
        m = motor_con_conocimiento()
        producto(m, 60, 'tecnologia')                     # Kit Arduino, en el carrito
        producto(m, 61, 'tecnologia')                     # Multímetro: se compró junto al kit
        producto(m, 62, 'tecnologia')                     # Protoboard: también va con el kit, pero ya está en el carrito
        m.hecho('comprados_juntos', 60, 61)
        m.hecho('comprados_juntos', 60, 62)
        m.hecho('en_carrito', 1, 60)
        m.hecho('en_carrito', 1, 62)
        self.assertEqual(self.recomendados(m), {(61, 'R24')})
        self.assertEqual({s['R'] for s in m.consultar(('vetado', 1, 62, R))}, {'R25'})
        self.assertEqual({s['R'] for s in m.consultar(('vetado', 1, 60, R))}, {'R25'})

    def test_franjas_del_dia(self):
        self.assertEqual([franja_de(h) for h in (0, 5, 6, 10, 11, 14, 15, 19, 20, 23)],
                         ['noche', 'noche', 'mañana', 'mañana', 'mediodía', 'mediodía', 'tarde', 'tarde',
                          'noche', 'noche'])

    def test_r22_impulsa_sus_otras_categorias(self):
        m = motor_con_conocimiento()
        m.hecho('dominante', 1, 'tecnologia')
        producto(m, 40, 'tecnologia')
        producto(m, 41, 'libros')                         # compró libros una vez: R22 lo impulsa
        producto(m, 42, 'ropa')                           # nunca compró ropa: nadie lo impulsa
        m.hecho('compra', 1, 1, 'tecnologia', 'sin_producto')
        m.hecho('compra', 1, 2, 'libros', 'sin_producto')
        self.assertEqual(self.recomendados(m), {(40, 'R10'), (41, 'R22')})

    def test_r22_cupo_por_categoria(self):
        def rec(pid, categoria, puntaje):
            return Recomendacion(pid, f'P{pid}', categoria, Decimal(1), puntaje=puntaje)
        ordenadas = [rec(1, 'tecnologia', .9), rec(2, 'tecnologia', .8), rec(3, 'tecnologia', .7),
                     rec(4, 'tecnologia', .6), rec(5, 'tecnologia', .5), rec(6, 'libros', .2)]
        self.assertEqual([r.producto_id for r in repartir(ordenadas, 5)], [1, 2, 3, 4, 6])
        solo_una = ordenadas[:5]                          # sin otras categorías, se llena igual
        self.assertEqual([r.producto_id for r in repartir(solo_una, 5)], [1, 2, 3, 4, 5])
        # con 4 lugares el cupo es 2; libros entra y el lugar que sobra vuelve a tecnología
        self.assertEqual([r.producto_id for r in repartir(ordenadas, 4)], [1, 2, 3, 6])

    def test_r21_no_vuelve_a_ofrecer_lo_ya_comprado_salvo_consumo(self):
        m = motor_con_conocimiento()
        m.hecho('dominante', 1, 'tecnologia')
        producto(m, 30, 'tecnologia')                     # ya lo compró: R21
        producto(m, 31, 'tecnologia')                     # no lo ha comprado: R10 lo impulsa
        producto(m, 32, 'tecnologia')                     # comprado junto a 30 y también ya comprado
        producto(m, 33, 'comida')                         # comida: se puede recomprar (R14)
        m.hecho('compra', 1, 1, 'tecnologia', 30)
        m.hecho('compra', 1, 2, 'tecnologia', 32)
        m.hecho('compra', 1, 3, 'comida', 33)
        m.hecho('compra', 1, 4, 'comida', 33)
        m.hecho('comprados_juntos', 30, 32)
        self.assertEqual({s['R'] for s in m.consultar(('vetado', 1, 30, R))}, {'R21'})
        self.assertFalse(m.se_cumple(('vetado', 1, 33, '_')))
        # 33 es comida: se recompra (R14) y además es otra categoría donde compra (R22)
        self.assertEqual(self.recomendados(m), {(31, 'R10'), (33, 'R14'), (33, 'R22')})

    def test_diagnosticos_y_reglas_causales(self):
        m = motor_con_conocimiento()
        producto(m, 20, 'comida', precio=35)
        producto(m, 21, 'comida', precio=40)
        producto(m, 22, 'libros', precio=900)
        for compra in range(3):
            m.hecho('compra', 1, compra, 'comida', 20)    # 3 compras del mismo producto de comida
        m.hecho('comprados_juntos', 20, 21)
        m.hecho('favorito', 1, 22)
        m.hecho('ticket_promedio', 1, Decimal('35'))

        self.assertTrue(m.se_cumple(('frecuente', 1, 'comida')))            # R03
        self.assertFalse(m.se_cumple(('historial_corto', 1)))               # R06 (tiene 3)
        self.assertTrue(m.se_cumple(('recurrente', 1, 20)))                 # R08
        self.assertTrue(m.se_cumple(('interes_explicito', 1, 22)))          # R07
        self.assertTrue(m.se_cumple(('fuera_de_rango', 1, 22)))             # R09: 900 > 2 × 35
        self.assertEqual(self.recomendados(m), {(20, 'R14'), (21, 'R13'), (22, 'R12')})

    def test_r15_es_no_monotona(self):
        m = motor_con_conocimiento()
        producto(m, 30, 'ropa')
        m.hecho('popular', 30)
        self.assertEqual(self.recomendados(m), {(30, 'R15')})              # sin compras: populares
        m.hecho('compra', 1, 1, 'ropa', 'sin_producto')                     # llega la primera compra…
        self.assertEqual(self.recomendados(m), set())                       # …y R15 se retracta
        self.assertTrue(m.se_cumple(('historial_corto', 1)))


class ExpertoTests(TestCase):

    def setUp(self):
        self.ana = crear_usuario('ana@test.com', nombre='Ana Lopez')
        self.luis = crear_usuario('luis@test.com', rol='vendedor', nombre='Luis Diaz')
        self.cables = self.producto('Cables Ethernet', 'tecnologia', 250)
        self.mouse = self.producto('Mouse inalambrico', 'tecnologia', 300)
        self.prueba = self.producto('12321321', 'tecnologia', 100)
        self.agotado = self.producto('Teclado', 'tecnologia', 500, inventario=0)
        self.pizza = self.producto('Pizza', 'comida', 40)
        for fecha in ['2026-05-14 08:00:00', '2026-05-15 08:00:00']:
            self.compra(self.ana, 'Cables Ethernet', 'tecnologia', fecha)

    def producto(self, nombre, categoria, precio, inventario=5):
        return sql(
            "INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
            "VALUES (%s, %s, %s, %s, %s, 'disponible', 1)", [self.luis, nombre, precio, categoria, inventario])

    def compra(self, comprador, nombre, categoria, fecha, importe=250):
        sql("INSERT INTO compra_realizada (comprador_id, vendedor_id, nombre, categoria, precio_pagado, cantidad, fecha) "
            "VALUES (%s, %s, %s, %s, %s, 1, %s)", [comprador, self.luis, nombre, categoria, importe, fecha])

    def test_inferir_recomienda_y_explica(self):
        resultado = inferir(self.ana)
        ids = [r.producto_id for r in resultado.recomendaciones]
        # ni prueba, ni agotado, ni pizza, ni los cables que ya compró (R21)
        self.assertEqual(set(ids), {self.mouse})
        self.assertIn(('R06', 'Todavía te conocemos poco; estas sugerencias pueden variar'), resultado.diagnosticos)
        rec = resultado.recomendaciones[0]
        self.assertEqual(rec.reglas, ['R10'])
        self.assertEqual(rec.razones, ['La mayoría de tus compras son de Tecnología'])
        self.assertEqual(rec.confianza, 'baja')
        self.assertAlmostEqual(rec.probabilidad, 3 / 8)                     # (2 + 1) / (2 + 6)

    def test_por_que_no(self):
        self.assertEqual(por_que_no(self.ana, self.prueba)[0][0], 'R18')
        self.assertEqual(por_que_no(self.ana, self.agotado)[0][0], 'R17')
        self.assertEqual(por_que_no(self.luis, self.pizza)[0][0], 'R19')
        self.assertEqual(por_que_no(self.ana, self.cables),
                         [('R21', 'Ya lo compraste; te mostramos otras opciones')])
        self.assertIn('Ninguna regla', por_que_no(self.ana, self.pizza)[0][1])

    def test_estudiante_sin_compras_recibe_populares(self):
        nuevo = crear_usuario('nuevo@test.com', nombre='Nuevo')
        resultado = inferir(nuevo)
        self.assertEqual(resultado.diagnosticos[0][0], 'R05')
        self.assertEqual([r.reglas for r in resultado.recomendaciones], [['R15']])
        self.assertEqual(resultado.recomendaciones[0].producto_id, self.cables)

    def test_comando_inferir_con_arbol(self):
        salida = StringIO()
        call_command('inferir', str(self.ana), '--arbol', stdout=salida)
        texto = salida.getvalue()
        self.assertIn(f'?- recomendable(usuario_{self.ana}, P).', texto)
        self.assertIn('⇒ R10', texto)
        self.assertIn('✘', texto)
        self.assertNotIn('Ana Lopez', texto)
        salida = StringIO()
        call_command('inferir', str(self.ana), '--por-que-no', str(self.prueba), stdout=salida)
        self.assertIn('[R18]', salida.getvalue())

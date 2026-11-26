"""Pruebas de la evaluación (manage.py evaluar) y de esconder compras en la memoria."""
import os
import tempfile
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase

from proyectof.tests import crear_usuario, sql
from recomendador import ia
from recomendador.experto import inferir
from recomendador.hechos import historial
from recomendador.management.commands.evaluar import evaluar_usuario, medir, resumen


class EvaluarTests(TestCase):

    def setUp(self):
        self.ana = crear_usuario('ana@campusgo.test', nombre='Ana Lopez')
        self.luis = crear_usuario('luis@test.com', rol='vendedor', nombre='Luis Diaz')
        self.cables = self.producto('Cables Ethernet', 'tecnologia')
        self.mouse = self.producto('Mouse', 'tecnologia')
        self.teclado = self.producto('Teclado', 'tecnologia')
        self.pizza = self.producto('Pizza', 'comida')
        for fecha, nombre in [('2026-09-01 10:00:00', 'Cables Ethernet'), ('2026-09-08 10:00:00', 'Mouse'),
                              ('2026-09-15 10:00:00', 'Teclado')]:
            sql("INSERT INTO compra_realizada (comprador_id, vendedor_id, nombre, categoria, precio_pagado, cantidad, fecha) "
                "VALUES (%s, %s, %s, 'tecnologia', 100, 1, %s)", [self.ana, self.luis, nombre, fecha])

    def producto(self, nombre, categoria):
        return sql("INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
                   "VALUES (%s, %s, 100, %s, 5, 'disponible', 1)", [self.luis, nombre, categoria])

    def test_ocultar_una_compra_la_vuelve_recomendable(self):
        self.assertNotIn(self.mouse, [r.producto_id for r in inferir(self.ana).recomendaciones])  # R21
        compra_mouse = next(c for c in historial(self.ana) if c.nombre == 'Mouse')
        oculta = inferir(self.ana, ocultar=frozenset({compra_mouse.id}))
        self.assertIn(self.mouse, [r.producto_id for r in oculta.recomendaciones])
        self.assertEqual(oculta.memoria.perfil.total_compras, 2)

    def test_retencion_y_metricas_del_experto(self):
        fila = evaluar_usuario(self.ana)
        self.assertEqual(fila['experto']['coherencia'], None)    # ya compró todo: no le queda nada que recomendar
        self.assertEqual(fila['retencion'], {'pruebas': 3, 'categoria': 3, 'producto': 3})
        self.assertNotIn('Ana Lopez', str(fila))

    def test_medir(self):
        compras = historial(self.ana)
        metricas = medir([(1, 'Cables Ethernet', 'tecnologia'), (2, 'Pizza', 'comida')], compras, 'tecnologia', False)
        self.assertEqual((metricas['coherencia'], metricas['dominante'], metricas['repetidas'], metricas['categorias']),
                         (50, 50, 1, 2))

    def test_resumen(self):
        filas = [evaluar_usuario(self.ana)]
        self.assertEqual(resumen(filas)['retencion_producto'], 100)

    def test_comando_con_markdown_y_ia_falsa(self):
        ruta = os.path.join(tempfile.mkdtemp(), 'evaluacion.md')
        candidatos = {p.id: p for p in ia.candidatos_para(self.ana)}
        resultado = ia.ResultadoIA(self.ana, 'modelo-falso', descartadas=[999], recomendaciones=[
            ia.Recomendacion(candidatos[self.pizza], 'Para variar.', 'baja')])
        salida = StringIO()
        with mock.patch('recomendador.management.commands.evaluar.ia.recomendar_con_ia', return_value=resultado):
            call_command('evaluar', '--simulados', '--ia', '--markdown', ruta, stdout=salida)
        texto = open(ruta, encoding='utf-8').read()
        self.assertIn(f'Usuario_{self.ana}', texto)
        self.assertIn('| modelo-falso |', texto)
        self.assertIn('3 de 3', texto)
        self.assertNotIn('Ana Lopez', texto + salida.getvalue())

    def test_hora_fija_para_repetir_la_evaluacion(self):
        salida = StringIO()
        call_command('evaluar', str(self.ana), '--hora', '8', stdout=salida)
        self.assertIn('retención con 3 compras escondidas', salida.getvalue())
        with self.assertRaises(CommandError):
            call_command('evaluar', str(self.ana), '--hora', '25', stdout=StringIO())

    def test_sin_usuarios_es_error(self):
        with self.assertRaises(CommandError):
            call_command('evaluar', stdout=StringIO())

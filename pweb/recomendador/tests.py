import json
import tempfile
from datetime import datetime, timedelta
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from proyectof.tests import PASSWORD, crear_usuario, sql
from recomendador import hechos
from recomendador.hechos import Compra
from recomendador.perfil import construir_perfil

INICIO = datetime(2026, 5, 14, 8, 56, 6)


def compra(id, comprador=1, vendedor=2, nombre='Laptop HP', segundos=0, cantidad=1, importe='100',
           categoria='tecnologia'):
    return Compra(id, comprador, vendedor, nombre, categoria, cantidad, Decimal(importe),
                  INICIO + timedelta(seconds=segundos))


def ids(lista):
    return [c.id for c in lista]


class NombresDePruebaTests(SimpleTestCase):

    def test_detecta_los_nombres_del_muestreo(self):
        for nombre in ['21332', '12321321', 'ewrwr', 'hvjhvvhjjkjb', 'Leshe Shabo', 'leshe shabo2']:
            with self.subTest(nombre=nombre):
                self.assertTrue(hechos.es_nombre_de_prueba(nombre))

    def test_no_marca_productos_reales(self):
        reales = [
            'Mochila Adidas', 'Grand Theft Auto VI', 'RTX 6090', 'Cables Ethernet', 'Laptop HP 240 G9 14"',
            'Calculadora cientIfica Casio fx881ex', 'Curso De Ingles Intensivo', 'Sandwich',
            'Suéter RE4 Leon', 'jersey chelsea 2012', 'Bocchichona', 'lulu', 'Magia Wii', 'Instrumentos',
        ]
        for nombre in reales:
            with self.subTest(nombre=nombre):
                self.assertFalse(hechos.es_nombre_de_prueba(nombre))


class LimpiezaTests(SimpleTestCase):

    def test_checkouts_repetidos_cuentan_una_vez(self):
        # Como las compras 7, 8 y 9: mismo pedido con 17 y 19 segundos de diferencia.
        resultado = hechos.limpiar([compra(7), compra(8, segundos=17), compra(9, segundos=36)])
        self.assertEqual(ids(resultado.compras), [7])
        self.assertEqual(ids(resultado.descartadas[hechos.DUPLICADO]), [8, 9])

    def test_compras_iguales_separadas_por_minutos_son_distintas(self):
        resultado = hechos.limpiar([compra(1), compra(2, segundos=600)])
        self.assertEqual(ids(resultado.compras), [1, 2])

    def test_otra_cantidad_no_es_duplicado(self):
        resultado = hechos.limpiar([compra(1), compra(2, segundos=5, cantidad=2, importe='200')])
        self.assertEqual(ids(resultado.compras), [1, 2])

    def test_descarta_autocompras_y_nombres_de_prueba(self):
        resultado = hechos.limpiar([compra(1, comprador=2), compra(2, nombre='21332'), compra(3)])
        self.assertEqual(ids(resultado.compras), [3])
        self.assertEqual(ids(resultado.descartadas[hechos.AUTOCOMPRA]), [1])
        self.assertEqual(ids(resultado.descartadas[hechos.NOMBRE_PRUEBA]), [2])

    def test_cuentas_demo_solo_se_descartan_si_se_pide(self):
        compras = [compra(1, comprador=21), compra(2, comprador=5)]
        self.assertEqual(ids(hechos.limpiar(compras, demo={21}).compras), [1, 2])
        sin_demo = hechos.limpiar(compras, demo={21}, excluir_demo=True)
        self.assertEqual(ids(sin_demo.compras), [2])
        self.assertEqual(ids(sin_demo.descartadas[hechos.CUENTA_DEMO]), [1])


def crear_compra(comprador, vendedor, nombre, fecha, categoria='tecnologia', cantidad=1, importe=100):
    return sql(
        "INSERT INTO compra_realizada (comprador_id, vendedor_id, nombre, categoria, precio_pagado, cantidad, fecha) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        [comprador, vendedor, nombre, categoria, importe, cantidad, fecha],
    )


class HechosDesdeLaBaseTests(TestCase):

    def setUp(self):
        self.comprador = crear_usuario('comprador@test.com', nombre='Ana Lopez')
        self.vendedor = crear_usuario('vendedor@test.com', rol='vendedor', nombre='Luis Diaz')

    def test_cuentas_demo(self):
        demo_a = crear_usuario('a@test.com', nombre='Cliente Test')
        hash_compartido = '$2b$12$' + 'x' * 53
        demo_b = crear_usuario('b@test.com', nombre='Uno', password='a')
        demo_c = crear_usuario('c@test.com', nombre='Dos', password='a')
        sql("UPDATE usuarios SET password = %s WHERE id IN (%s, %s)", [hash_compartido, demo_b, demo_c])

        self.assertEqual(hechos.cuentas_demo(), {demo_a, demo_b, demo_c})

    def test_historial_limpio_de_un_usuario(self):
        crear_compra(self.comprador, self.vendedor, 'Audifonos', '2026-05-14 08:00:00')
        crear_compra(self.comprador, self.vendedor, 'Audifonos', '2026-05-14 08:00:20')
        crear_compra(self.comprador, self.vendedor, 'ewrwr', '2026-05-14 09:00:00')
        crear_compra(self.vendedor, self.comprador, 'Pizza', '2026-05-14 10:00:00', categoria='comida')

        historial = hechos.historial(self.comprador)
        self.assertEqual([c.nombre for c in historial], ['Audifonos'])

    def test_productos_candidatos_aplican_r3_y_r4(self):
        def producto(nombre, inventario=1, activo=1, estado='disponible'):
            return sql(
                "INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
                "VALUES (%s, %s, 50, 'comida', %s, %s, %s)",
                [self.vendedor, nombre, inventario, estado, activo],
            )
        bueno = producto('Burritos')
        producto('Sin inventario', inventario=0)
        producto('Inactivo', activo=0)
        producto('Pausado', estado='pausado')
        producto('12321321')

        self.assertEqual([p.id for p in hechos.productos_candidatos()], [bueno])

    def test_comando_muestreo_exporta_sin_datos_personales(self):
        crear_compra(self.comprador, self.vendedor, 'Audifonos', '2026-05-14 08:00:00', importe=300)
        crear_compra(self.comprador, self.comprador, 'Mi producto', '2026-05-14 08:30:00')

        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / 'muestreo.json'
            salida = StringIO()
            call_command('muestreo', salida=str(ruta), stdout=salida)
            datos = json.loads(ruta.read_text(encoding='utf-8'))

        self.assertIn('Compras limpias: 1', salida.getvalue())
        self.assertEqual(datos['compras'][0]['usuario'], f'Usuario_{self.comprador}')
        self.assertEqual(datos['compras'][0]['importe'], '300.00')
        self.assertEqual(datos['descartadas'][0]['motivo'], hechos.AUTOCOMPRA)
        texto = json.dumps(datos)
        self.assertNotIn('Ana Lopez', texto)
        self.assertNotIn('comprador@test.com', texto)


class PerfilDeConsumoTests(SimpleTestCase):

    def test_peso_por_proporcion_de_compras_y_r2(self):
        # 3 compras de tecnología (R2: peso x1.5 = 4.5) y 1 de comida (peso 1): 4.5/5.5 y 1/5.5.
        compras = [compra(i, nombre=f'Producto {i}', segundos=i * 600) for i in range(1, 4)]
        compras.append(compra(4, nombre='Pizza', categoria='comida', importe='5000', segundos=3000))
        perfil = construir_perfil(1, compras)

        tecnologia, comida = perfil.categorias
        self.assertEqual(perfil.dominante.categoria, 'tecnologia')
        self.assertTrue(tecnologia.frecuente)
        self.assertFalse(comida.frecuente)
        self.assertAlmostEqual(tecnologia.peso, 4.5 / 5.5)
        self.assertAlmostEqual(comida.peso, 1 / 5.5)
        self.assertEqual(perfil.gasto_total, Decimal('5300'))
        self.assertEqual(perfil.ticket_promedio, Decimal('1325'))

    def test_unidades_y_gasto_no_cambian_el_peso(self):
        # Una compra de 8 cargadores caros pesa lo mismo que una compra de 1 libro.
        perfil = construir_perfil(1, [
            compra(1, nombre='Cargadores', cantidad=8, importe='3600'),
            compra(2, nombre='Libro', categoria='libros', importe='340', segundos=600),
        ])
        self.assertEqual([c.peso for c in perfil.categorias], [0.5, 0.5])
        self.assertEqual(perfil.categorias[0].unidades, 8)
        # Con el mismo peso gana la categoría en la que gastó más.
        self.assertEqual(perfil.dominante.categoria, 'tecnologia')

    def test_productos_mas_comprados(self):
        perfil = construir_perfil(1, [
            compra(1, nombre='Bocchichona', categoria='servicios'),
            compra(2, nombre='Bocchichona', categoria='servicios', segundos=600),
            compra(3, nombre='Pizza', categoria='comida', segundos=1200),
        ])
        self.assertEqual(perfil.productos, [('Bocchichona', 2), ('Pizza', 1)])

    def test_usuario_sin_compras(self):
        perfil = construir_perfil(1, [])
        self.assertTrue(perfil.vacio)
        self.assertIsNone(perfil.dominante)
        self.assertEqual(perfil.ticket_promedio, 0)


class PerfilEnLaPaginaTests(TestCase):

    def setUp(self):
        self.comprador = crear_usuario('comprador@test.com', nombre='Ana Lopez')
        self.vendedor = crear_usuario('vendedor@test.com', rol='vendedor', nombre='Luis Diaz')
        self.client.post(reverse('login'), {'email': 'comprador@test.com', 'password': PASSWORD})

    def test_sin_compras_muestra_mensaje(self):
        respuesta = self.client.get(reverse('perfil'))
        self.assertContains(respuesta, 'Tu perfil de consumo')
        self.assertContains(respuesta, 'Todavía no tienes compras')

    def test_muestra_categorias_y_r2(self):
        for minuto in range(3):
            crear_compra(self.comprador, self.vendedor, 'Burritos', f'2026-05-14 08:0{minuto * 3}:00',
                         categoria='comida', importe=35)
        crear_compra(self.comprador, self.vendedor, 'Audifonos', '2026-05-14 09:00:00', importe=300)
        crear_compra(self.comprador, self.vendedor, 'ewrwr', '2026-05-14 10:00:00')

        respuesta = self.client.get(reverse('perfil'))
        self.assertEqual(respuesta.context['perfil_consumo'].total_compras, 4)
        self.assertContains(respuesta, '🍕 Comida')
        self.assertContains(respuesta, 'Frecuente')
        self.assertContains(respuesta, 'Burritos ×3')
        self.assertNotContains(respuesta, 'ewrwr')

    def test_comando_perfil(self):
        crear_compra(self.comprador, self.vendedor, 'Audifonos', '2026-05-14 09:00:00', importe=300)
        salida = StringIO()
        call_command('perfil', stdout=salida)
        self.assertIn(f'Usuario_{self.comprador}', salida.getvalue())
        self.assertIn('dominante: tecnologia', salida.getvalue())
        self.assertNotIn('Ana Lopez', salida.getvalue())

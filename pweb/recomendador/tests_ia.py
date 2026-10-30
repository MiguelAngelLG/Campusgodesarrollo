"""Pruebas de la integración con Claude. Nunca llaman a la API real: usan un cliente falso."""
import json
import os
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase, override_settings

from proyectof.tests import crear_usuario, sql
from recomendador import ia
from recomendador.hechos import Producto
from recomendador.perfil import construir_perfil

CANDIDATOS = [
    Producto(15, 10, 'Cables Ethernet', 'tecnologia', Decimal('250'), 2),
    Producto(21, 12, 'Burritos', 'comida', Decimal('35'), 18),
    Producto(34, 17, 'Libreta Universitaria', 'libros', Decimal('150'), 2),
]


def respuesta(datos, stop_reason='end_turn', modelo='claude-opus-5-5'):
    texto = datos if isinstance(datos, str) else json.dumps(datos)
    return SimpleNamespace(
        stop_reason=stop_reason,
        model=modelo,
        content=[SimpleNamespace(type='thinking', thinking=''), SimpleNamespace(type='text', text=texto)],
        usage=SimpleNamespace(input_tokens=1000, output_tokens=500),
    )


class ClienteFalso:
    """Imita anthropic.Anthropic: guarda la solicitud y regresa una respuesta fija."""

    def __init__(self, resp):
        self.solicitudes = []
        crear = lambda **solicitud: self.solicitudes.append(solicitud) or resp
        self.messages = SimpleNamespace(create=crear)
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=crear))


class SolicitudTests(SimpleTestCase):

    def test_solicitud_con_esquema_y_respaldo(self):
        solicitud = ia.construir_solicitud(construir_perfil(1, []), CANDIDATOS)
        self.assertEqual(solicitud['model'], 'claude-opus-5-5')
        self.assertEqual(solicitud['output_config']['format']['schema'], ia.ESQUEMA)
        self.assertEqual(solicitud['output_config']['effort'], 'low')
        self.assertEqual(solicitud['fallbacks'], 'default')
        self.assertNotIn('thinking', solicitud)
        self.assertIn('"producto_id":21', solicitud['messages'][0]['content'])

    @override_settings(IA_MODELO='claude-haiku-5-5')
    def test_haiku_no_lleva_respaldo(self):
        solicitud = ia.construir_solicitud(construir_perfil(1, []), CANDIDATOS)
        self.assertNotIn('fallbacks', solicitud)
        self.assertNotIn('betas', solicitud)

    def test_costo_estimado(self):
        resultado = ia.ResultadoIA(1, 'claude-opus-5-5', tokens_entrada=1000, tokens_salida=500)
        self.assertEqual(resultado.costo_estimado, Decimal('0.014'))  # 1000*4/1M + 500*20/1M


class InterpretarRespuestaTests(SimpleTestCase):

    def test_valida_productos_y_respeta_el_limite(self):
        datos = {
            'resumen_perfil': 'Le interesa la tecnología.',
            'recomendaciones': [
                {'producto_id': 15, 'razon': 'Compras tecnología seguido.', 'confianza': 'alta'},
                {'producto_id': 999, 'razon': 'Inventado.', 'confianza': 'alta'},
                {'producto_id': 15, 'razon': 'Repetido.', 'confianza': 'media'},
                {'producto_id': 21, 'razon': 'Comida popular.', 'confianza': 'media'},
                {'producto_id': 34, 'razon': 'Sobra.', 'confianza': 'baja'},
            ],
        }
        resultado = ia.interpretar_respuesta(respuesta(datos), 7, CANDIDATOS, cantidad=2)
        self.assertEqual([r.producto.id for r in resultado.recomendaciones], [15, 21])
        self.assertEqual(resultado.descartadas, [999, 15, 34])
        self.assertEqual(resultado.resumen_perfil, 'Le interesa la tecnología.')
        self.assertEqual(resultado.tokens_entrada, 1000)

    def test_rechazo_y_errores(self):
        with self.assertRaises(ia.ErrorIA):
            ia.interpretar_respuesta(respuesta({}, stop_reason='refusal'), 1, CANDIDATOS)
        with self.assertRaises(ia.ErrorIA):
            ia.interpretar_respuesta(respuesta({}, stop_reason='max_tokens'), 1, CANDIDATOS)
        with self.assertRaises(ia.ErrorIA):
            ia.interpretar_respuesta(respuesta('esto no es json'), 1, CANDIDATOS)

    def test_sin_llave_la_ia_esta_desactivada(self):
        with mock.patch.dict(os.environ):
            os.environ.pop('ANTHROPIC_API_KEY', None)
            self.assertFalse(ia.ia_configurada())
            with self.assertRaises(ia.IANoConfigurada):
                ia.recomendar_con_ia(1)


class RecomendarConBaseTests(TestCase):

    def setUp(self):
        self.comprador = crear_usuario('comprador@test.com', nombre='Ana Lopez')
        self.vendedor = crear_usuario('vendedor@test.com', rol='vendedor', nombre='Luis Diaz')
        self.ajeno = sql(
            "INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
            "VALUES (%s, 'Audifonos', 300, 'tecnologia', 3, 'disponible', 1)", [self.vendedor])
        self.propio = sql(
            "INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
            "VALUES (%s, 'Mis apuntes', 50, 'libros', 3, 'disponible', 1)", [self.comprador])
        sql("INSERT INTO compra_realizada (comprador_id, vendedor_id, nombre, categoria, precio_pagado, cantidad) "
            "VALUES (%s, %s, 'Cables', 'tecnologia', 250, 1)", [self.comprador, self.vendedor])

    def test_recomendar_con_cliente_falso(self):
        cliente = ClienteFalso(respuesta({
            'resumen_perfil': 'Compra tecnología.',
            'recomendaciones': [
                {'producto_id': self.ajeno, 'razon': 'Va con tus cables.', 'confianza': 'alta'},
                {'producto_id': self.propio, 'razon': 'Es suyo.', 'confianza': 'baja'},
            ],
        }))
        resultado = ia.recomendar_con_ia(self.comprador, cliente=cliente)

        self.assertEqual([r.producto.id for r in resultado.recomendaciones], [self.ajeno])
        self.assertEqual(resultado.descartadas, [self.propio])  # no se recomiendan sus propios productos
        enviado = cliente.solicitudes[0]['messages'][0]['content']
        self.assertIn('Audifonos', enviado)
        self.assertNotIn('Mis apuntes', enviado)
        self.assertNotIn('Ana Lopez', enviado)
        self.assertNotIn('comprador@test.com', enviado)

    def test_comando_simular_no_necesita_llave(self):
        salida = StringIO()
        with mock.patch.dict(os.environ):
            os.environ.pop('ANTHROPIC_API_KEY', None)
            call_command('probar_ia', str(self.comprador), '--simular', stdout=salida)
            with self.assertRaises(CommandError):
                call_command('probar_ia', str(self.comprador), stdout=StringIO())
        self.assertIn('1 candidatos', salida.getvalue())
        self.assertIn('Audifonos', salida.getvalue())

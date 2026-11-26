"""Pruebas de la integración con la IA (Claude y Gemini). Nunca llaman a la API real: usan
clientes falsos."""
import io
import json
import os
import urllib.error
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


@override_settings(IA_PROVEEDOR='claude')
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


@override_settings(IA_PROVEEDOR='claude')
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


@override_settings(IA_PROVEEDOR='claude')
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

    @override_settings(IA_PROVEEDOR='gemini', IA_GEMINI_MODELOS=['modelo-a'])
    def test_recomendar_con_gemini_falso(self):
        abrir = AbrirFalso([respuesta_gemini({
            'resumen_perfil': 'Compra tecnología.',
            'recomendaciones': [
                {'producto_id': self.ajeno, 'razon': 'Va con tus cables.', 'confianza': 'alta'},
                {'producto_id': self.propio, 'razon': 'Es suyo.', 'confianza': 'baja'},
            ],
        })])
        cliente = ia.ClienteGemini('llave-falsa', ['modelo-a'], abrir=abrir)
        resultado = ia.recomendar_con_ia(self.comprador, cliente=cliente)
        self.assertEqual([r.producto.id for r in resultado.recomendaciones], [self.ajeno])
        self.assertEqual(resultado.descartadas, [self.propio])           # R20 también manda sobre Gemini
        self.assertEqual(resultado.modelo, 'modelo-a')
        enviado = abrir.cuerpos[0]['contents'][0]['parts'][0]['text']
        self.assertNotIn('Ana Lopez', enviado)
        self.assertNotIn('comprador@test.com', enviado)


class AbrirFalso:
    """Imita urllib.request.urlopen: regresa (o lanza) lo que se le indique, en orden."""

    def __init__(self, resultados):
        self.resultados = list(resultados)
        self.urls, self.cuerpos, self.llaves = [], [], []

    def __call__(self, peticion, timeout=None):
        self.urls.append(peticion.full_url)
        self.cuerpos.append(json.loads(peticion.data))
        self.llaves.append(peticion.get_header('X-goog-api-key'))
        resultado = self.resultados.pop(0)
        if isinstance(resultado, Exception):
            raise resultado
        return io.BytesIO(json.dumps(resultado).encode())


def respuesta_gemini(datos, fin='STOP'):
    return {
        'candidates': [{'content': {'parts': [{'text': json.dumps(datos)}]}, 'finishReason': fin}],
        'usageMetadata': {'promptTokenCount': 900, 'candidatesTokenCount': 120},
    }


def error_http(codigo):
    return urllib.error.HTTPError('https://gemini', codigo, 'error', {}, io.BytesIO(b'{}'))


class GeminiTests(SimpleTestCase):

    def solicitud(self):
        with override_settings(IA_PROVEEDOR='gemini'):
            return ia.construir_solicitud(construir_perfil(1, []), CANDIDATOS)

    def test_esquema_en_formato_gemini(self):
        esquema = ia.esquema_gemini(ia.ESQUEMA)
        self.assertEqual(esquema['type'], 'OBJECT')
        self.assertEqual(esquema['properties']['recomendaciones']['items']['properties']['producto_id']['type'],
                         'INTEGER')
        self.assertNotIn('additionalProperties', json.dumps(esquema))

    def test_cuerpo_lleva_instrucciones_candidatos_y_json(self):
        cuerpo = ia.ClienteGemini('llave', ['m']).cuerpo(self.solicitud())
        self.assertIn('Campus Go', cuerpo['systemInstruction']['parts'][0]['text'])
        self.assertIn('"producto_id":21', cuerpo['contents'][0]['parts'][0]['text'])
        self.assertEqual(cuerpo['generationConfig']['responseMimeType'], 'application/json')

    def test_si_el_primer_modelo_esta_saturado_usa_el_siguiente(self):
        abrir = AbrirFalso([error_http(503), respuesta_gemini({'recomendaciones': [], 'resumen_perfil': ''})])
        cliente = ia.ClienteGemini('llave-falsa', ['rapido', 'ligero'], abrir=abrir)
        resp = cliente.generar(self.solicitud())
        self.assertEqual(resp.model, 'ligero')
        self.assertEqual(cliente.intentos, [('rapido', 503), ('ligero', 'ok')])
        self.assertIn('/models/ligero:generateContent', abrir.urls[1])
        self.assertEqual(abrir.llaves, ['llave-falsa', 'llave-falsa'])   # la llave va en el encabezado
        self.assertNotIn('llave-falsa', abrir.urls[0])                     # nunca en la URL

    def test_todos_saturados_o_llave_invalida_es_error(self):
        cliente = ia.ClienteGemini('x', ['a', 'b'], abrir=AbrirFalso([error_http(503), error_http(429)]))
        with self.assertRaises(ia.ErrorIA):
            cliente.generar(self.solicitud())
        cliente = ia.ClienteGemini('x', ['a', 'b'], abrir=AbrirFalso([error_http(403)]))
        with self.assertRaisesRegex(ia.ErrorIA, 'GEMINI_API_KEY'):
            cliente.generar(self.solicitud())

    def test_normaliza_rechazo_corte_y_tokens(self):
        resp = ia.ClienteGemini.normalizar({'promptFeedback': {'blockReason': 'SAFETY'}}, 'm')
        self.assertEqual(resp.stop_reason, 'refusal')
        resp = ia.ClienteGemini.normalizar(respuesta_gemini({}, fin='MAX_TOKENS'), 'm')
        self.assertEqual(resp.stop_reason, 'max_tokens')
        resp = ia.ClienteGemini.normalizar(respuesta_gemini({'recomendaciones': []}), 'm')
        self.assertEqual((resp.usage.input_tokens, resp.usage.output_tokens), (900, 120))

    @override_settings(IA_PROVEEDOR='gemini')
    def test_configurada_segun_el_proveedor(self):
        with mock.patch.dict(os.environ):
            os.environ.pop('GEMINI_API_KEY', None)
            os.environ['ANTHROPIC_API_KEY'] = 'algo'
            self.assertFalse(ia.ia_configurada())
            with self.assertRaisesRegex(ia.IANoConfigurada, 'GEMINI_API_KEY'):
                ia.recomendar_con_ia(1)
            os.environ['GEMINI_API_KEY'] = 'algo'
            self.assertTrue(ia.ia_configurada())

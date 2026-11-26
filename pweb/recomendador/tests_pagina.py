"""Pruebas de la interfaz del sistema experto: catálogo, página "Para ti" y gobernanza de la IA (R20)."""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from proyectof.tests import PASSWORD, crear_usuario, sql
from recomendador import ia


class PaginaTests(TestCase):

    def setUp(self):
        self.ana = crear_usuario('ana@test.com', nombre='Ana Lopez')
        self.luis = crear_usuario('luis@test.com', rol='vendedor', nombre='Luis Diaz')
        self.cables = self.producto('Cables Ethernet', 'tecnologia')
        self.mouse = self.producto('Mouse', 'tecnologia')
        self.prueba = self.producto('12321321', 'tecnologia')
        self.pizza = self.producto('Pizza', 'comida')
        sql("INSERT INTO compra_realizada (comprador_id, vendedor_id, nombre, categoria, precio_pagado, cantidad) "
            "VALUES (%s, %s, 'Cables Ethernet', 'tecnologia', 250, 1)", [self.ana, self.luis])
        self.client.post(reverse('login'), {'email': 'ana@test.com', 'password': PASSWORD})

    def producto(self, nombre, categoria):
        return sql(
            "INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
            "VALUES (%s, %s, 100, %s, 5, 'disponible', 1)", [self.luis, nombre, categoria])

    def test_catalogo_muestra_recomendados_con_su_porque(self):
        respuesta = self.client.get(reverse('catalogo'))
        self.assertContains(respuesta, 'Recomendado para ti')
        self.assertContains(respuesta, 'La mayoría de tus compras son de Tecnología')
        self.assertContains(respuesta, '<span class="regla-id">R10</span>', html=True)
        recomendados = [p['id'] for p in respuesta.context['recomendados']]
        self.assertEqual(recomendados, [self.mouse])                        # 12321321 (R18) y cables ya comprados (R21)

    def test_catalogo_sigue_funcionando_si_el_experto_falla(self):
        with mock.patch('recomendador.views.inferir', side_effect=RuntimeError('falla de prueba')), \
                self.assertLogs('recomendador.views', level='ERROR'):
            respuesta = self.client.get(reverse('catalogo'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, 'Recomendado para ti')
        self.assertContains(respuesta, 'Pizza')

    def test_pagina_para_ti(self):
        respuesta = self.client.get(reverse('para_ti'))
        self.assertContains(respuesta, 'Lo que sabemos de ti')
        self.assertContains(respuesta, 'Todavía te conocemos poco')         # R06
        self.assertContains(respuesta, 'Cables Ethernet')
        self.assertNotContains(respuesta, 'class="arbol"')

    def test_por_que_no_y_arbol(self):
        respuesta = self.client.get(reverse('para_ti'), {'producto': self.prueba})
        self.assertContains(respuesta, 'Su nombre parece de una publicación de prueba')
        respuesta = self.client.get(reverse('para_ti'), {'arbol': '1'})
        self.assertContains(respuesta, 'class="arbol"')
        self.assertContains(respuesta, 'R10 · impulsa(')

    def test_para_ti_pide_sesion(self):
        self.client.get(reverse('logout'))
        self.assertRedirects(self.client.get(reverse('para_ti')), reverse('login'), fetch_redirect_response=False)

    def resultado_ia(self, *ids):
        candidatos = {p.id: p for p in ia.candidatos_para(self.ana)}
        return ia.ResultadoIA(
            self.ana, 'gemini-prueba', resumen_perfil='Le gusta la tecnología.', descartadas=[999],
            recomendaciones=[ia.Recomendacion(candidatos[i], '<b>Te va a servir</b>', 'alta') for i in ids])

    def test_sugerencia_ia_en_json_con_cache(self):
        cache.clear()
        with mock.patch('recomendador.views.ia.recomendar_con_ia', return_value=self.resultado_ia(self.mouse)) as pedir:
            datos = self.client.get(reverse('sugerencia_ia')).json()
            otra = self.client.get(reverse('sugerencia_ia')).json()
            nueva = self.client.get(reverse('sugerencia_ia'), {'nuevo': '1'}).json()
        self.assertEqual(datos['estado'], 'ok')
        self.assertEqual([r['id'] for r in datos['recomendaciones']], [self.mouse])
        self.assertEqual(datos['recomendaciones'][0]['razon'], '<b>Te va a servir</b>')  # el JS lo pone como texto
        self.assertEqual(datos['descartadas'], 1)
        self.assertFalse(datos['en_cache'])
        self.assertTrue(otra['en_cache'])                                   # la segunda vez no llama a la IA
        self.assertFalse(nueva['en_cache'])
        self.assertEqual(pedir.call_count, 2)

    def test_sugerencia_ia_sin_llave_o_con_error_no_rompe(self):
        cache.clear()
        with mock.patch('recomendador.views.ia.recomendar_con_ia', side_effect=ia.IANoConfigurada('sin llave')):
            self.assertEqual(self.client.get(reverse('sugerencia_ia')).json()['estado'], 'no_configurada')
        with mock.patch('recomendador.views.ia.recomendar_con_ia', side_effect=ia.ErrorIA('Gemini saturado.')), \
                self.assertLogs('recomendador.views', level='WARNING'):
            datos = self.client.get(reverse('sugerencia_ia')).json()
        self.assertEqual(datos['estado'], 'error')
        self.assertIn('sistema experto sigue funcionando', datos['mensaje'])
        self.client.get(reverse('logout'))
        self.assertEqual(self.client.get(reverse('sugerencia_ia')).status_code, 401)

    def test_para_ti_muestra_el_boton_solo_si_hay_ia(self):
        with mock.patch('recomendador.views.ia.ia_configurada', return_value=True):
            self.assertContains(self.client.get(reverse('para_ti')), 'id="botonIA"')
        with mock.patch('recomendador.views.ia.ia_configurada', return_value=False):
            respuesta = self.client.get(reverse('para_ti'))
        self.assertNotContains(respuesta, 'id="botonIA"')
        self.assertContains(respuesta, 'La IA no está configurada')

    def sincronizar(self, cuerpo):
        return self.client.post(reverse('sincronizar_carrito'), cuerpo, content_type='application/json')

    def test_sincronizar_carrito_lo_vuelve_hecho_volatil(self):
        respuesta = self.sincronizar({'ids': [self.mouse, str(self.mouse), 'x']})
        self.assertEqual(respuesta.status_code, 400)                        # 'x' no es un id
        respuesta = self.sincronizar({'ids': [self.mouse, str(self.mouse)]})
        self.assertEqual(respuesta.json(), {'ok': True, 'productos': 1})
        self.assertEqual(self.client.session['carrito_ids'], [self.mouse])
        catalogo = self.client.get(reverse('catalogo'))
        self.assertEqual(catalogo.context['recomendados'], [])             # el mouse ya está en el carrito (R25)
        para_ti = self.client.get(reverse('para_ti'), {'producto': self.mouse})
        self.assertContains(para_ti, 'Ya está en tu carrito')
        self.assertContains(para_ti, 'lo que tienes en el carrito (1)')
        self.sincronizar({'ids': []})
        self.assertEqual([p['id'] for p in self.client.get(reverse('catalogo')).context['recomendados']], [self.mouse])

    def test_sincronizar_carrito_pide_sesion_y_post(self):
        self.assertEqual(self.client.get(reverse('sincronizar_carrito')).status_code, 405)
        self.client.get(reverse('logout'))
        self.assertEqual(self.sincronizar({'ids': [self.mouse]}).status_code, 401)

    def test_la_version_de_estaticos_cambia_tambien_con_el_javascript(self):
        from proyectof.context_processors import ESTATICOS, version_estaticos
        js = next(a for a in ESTATICOS if a.suffix == '.js')
        self.assertEqual(version_estaticos(None)['version_estaticos'],
                         max(int(a.stat().st_mtime) for a in ESTATICOS))
        self.assertGreaterEqual(version_estaticos(None)['version_estaticos'], int(js.stat().st_mtime))

    def test_pagina_con_sesion_avisa_donde_sincronizar(self):
        self.assertContains(self.client.get(reverse('catalogo')), 'data-sincronizar-carrito="/carrito/sincronizar/"')

    def test_r20_la_ia_solo_elige_entre_candidatos_aprobados(self):
        propio = self.producto('Mis apuntes', 'libros')
        sql("UPDATE productos SET vendedor_id = %s WHERE id = %s", [self.ana, propio])
        ids = {p.id for p in ia.candidatos_para(self.ana)}
        self.assertEqual(ids, {self.mouse, self.pizza})                     # sin R18 (prueba), R19 (propio) ni R21 (comprado)

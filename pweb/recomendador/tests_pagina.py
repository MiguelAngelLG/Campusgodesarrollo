"""Pruebas de la interfaz del sistema experto: catálogo, página "Para ti" y gobernanza de la IA (R20)."""
from unittest import mock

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

    def test_r20_la_ia_solo_elige_entre_candidatos_aprobados(self):
        propio = self.producto('Mis apuntes', 'libros')
        sql("UPDATE productos SET vendedor_id = %s WHERE id = %s", [self.ana, propio])
        ids = {p.id for p in ia.candidatos_para(self.ana)}
        self.assertEqual(ids, {self.mouse, self.pizza})                     # sin R18 (prueba), R19 (propio) ni R21 (comprado)

"""Pruebas de las mejoras de calidad encontradas al recorrer la página (favoritos, carrito y checkout)."""
import json

from django.test import TestCase
from django.urls import reverse

from proyectof.tests import PASSWORD, crear_usuario, sql


class BaseCalidad(TestCase):

    def setUp(self):
        self.ana = crear_usuario('ana@test.com', nombre='Ana Lopez')
        self.luis = crear_usuario('luis@test.com', rol='vendedor', nombre='Luis Diaz')
        self.burritos = self.producto(self.luis, 'Burritos', inventario=3)
        self.apuntes = self.producto(self.ana, 'Mis apuntes')
        self.client.post(reverse('login'), {'email': 'ana@test.com', 'password': PASSWORD})

    def producto(self, vendedor, nombre, inventario=5, activo=1):
        return sql(
            "INSERT INTO productos (vendedor_id, nombre, precio, categoria, inventario, estado, activo) "
            "VALUES (%s, %s, 35, 'comida', %s, 'disponible', %s)", [vendedor, nombre, inventario, activo])

    def comprar(self, *items):
        carrito = [{'id': str(pid), 'cantidad': cantidad} for pid, cantidad in items]
        return self.client.post(reverse('checkout'), {'cart_data': json.dumps(carrito)}, follow=True)


class FavoritosSinRecargarTests(BaseCalidad):

    def test_alternar_agrega_y_quita(self):
        url = reverse('alternar_favorito', args=[self.burritos])
        self.assertEqual(self.client.post(url).json(), {'favorito': True})
        self.assertEqual(sql("SELECT COUNT(*) FROM favoritos WHERE usuario_id = %s", [self.ana])[0][0], 1)
        self.assertEqual(self.client.post(url).json(), {'favorito': False})
        self.assertEqual(sql("SELECT COUNT(*) FROM favoritos WHERE usuario_id = %s", [self.ana])[0][0], 0)

    def test_alternar_valida_metodo_sesion_y_producto(self):
        url = reverse('alternar_favorito', args=[self.burritos])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(reverse('alternar_favorito', args=[99999])).status_code, 404)
        self.client.get(reverse('logout'))
        self.assertEqual(self.client.post(url).status_code, 401)

    def test_catalogo_marca_favoritos_y_productos_propios(self):
        self.client.post(reverse('alternar_favorito', args=[self.burritos]))
        respuesta = self.client.get(reverse('catalogo'))
        self.assertContains(respuesta, 'aria-pressed="true"')
        self.assertContains(respuesta, 'Es tuya')
        self.assertContains(respuesta, f'data-id="{self.burritos}"')
        self.assertNotContains(respuesta, f'data-id="{self.apuntes}"')      # no se puede agregar al carrito
        self.assertContains(respuesta, f'data-inventario="3"')
        self.assertContains(respuesta, 'campusgo.css?v=')                   # la hoja de estilos lleva versión


class CheckoutTests(BaseCalidad):

    def test_compra_exitosa_muestra_confirmacion(self):
        respuesta = self.comprar((self.burritos, 2))
        self.assertRedirects(respuesta, reverse('mis_compras'))
        self.assertContains(respuesta, '¡Compra realizada!')
        self.assertEqual(sql("SELECT inventario FROM productos WHERE id = %s", [self.burritos])[0][0], 1)

    def test_no_se_puede_comprar_un_producto_propio(self):
        respuesta = self.comprar((self.apuntes, 1))
        self.assertContains(respuesta, '«Mis apuntes» es una publicación tuya')
        self.assertEqual(sql("SELECT COUNT(*) FROM compra_realizada")[0][0], 0)

    def test_inventario_insuficiente_dice_cuantos_quedan(self):
        tamales = self.producto(self.luis, 'Tamales', inventario=4)
        respuesta = self.comprar((tamales, 1), (self.burritos, 9))
        self.assertContains(respuesta, 'Solo quedan 3 de «Burritos» y pediste 9')
        # La transacción se deshace completa: tampoco se registró la línea de los tamales.
        self.assertEqual(sql("SELECT COUNT(*) FROM compra_realizada")[0][0], 0)
        self.assertEqual(sql("SELECT inventario FROM productos WHERE id = %s", [tamales])[0][0], 4)

    def test_producto_ya_no_disponible(self):
        agotado = self.producto(self.luis, 'Teclado', inventario=0, activo=0)
        self.assertContains(self.comprar((agotado, 1)), '«Teclado» ya no está disponible')
        self.assertContains(self.comprar((99999, 1)), 'Un producto de tu carrito ya no está disponible')

    def test_carrito_mal_formado_no_rompe_la_pagina(self):
        for datos in ['no es json', json.dumps([{'id': 'x'}]), json.dumps([{'cantidad': 1}])]:
            respuesta = self.client.post(reverse('checkout'), {'cart_data': datos})
            self.assertEqual(respuesta.status_code, 200)
            self.assertContains(respuesta, 'Tu carrito llegó incompleto')

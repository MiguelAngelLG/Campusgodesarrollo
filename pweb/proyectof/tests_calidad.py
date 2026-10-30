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


class PedidosTests(BaseCalidad):
    """El vendedor ve sus pedidos con el punto de entrega y los marca como entregados."""

    def setUp(self):
        super().setUp()
        sql("UPDATE usuarios SET direccion = 'Edificio B, cafetería' WHERE id = %s", [self.ana])
        self.comprar((self.burritos, 2))
        self.venta = sql("SELECT id FROM ventas WHERE producto_id = %s", [self.burritos])[0][0]

    def entrar(self, email):
        self.client.get(reverse('logout'))
        self.client.post(reverse('login'), {'email': email, 'password': PASSWORD})

    def test_comprador_ve_por_entregar_y_luego_entregado(self):
        self.assertContains(self.client.get(reverse('mis_compras')), 'Por entregar')
        sql("UPDATE ventas SET estado = 'completada' WHERE id = %s", [self.venta])
        respuesta = self.client.get(reverse('mis_compras'))
        self.assertContains(respuesta, '✓ Entregado')
        self.assertNotContains(respuesta, 'Por entregar')

    def test_vendedor_ve_el_pedido_y_lo_entrega(self):
        self.entrar('luis@test.com')
        respuesta = self.client.get(reverse('mis_ventas'))
        self.assertContains(respuesta, 'Ana Lopez')
        self.assertContains(respuesta, 'Edificio B, cafetería')
        self.assertContains(respuesta, 'Burritos</strong> × 2')
        self.assertContains(respuesta, 'class="nav-contador"')             # contador en el menú

        respuesta = self.client.post(reverse('mis_ventas'), {'accion': 'entregar', 'venta_id': self.venta}, follow=True)
        self.assertContains(respuesta, 'Pedido marcado como entregado')
        self.assertEqual(sql("SELECT estado FROM ventas WHERE id = %s", [self.venta])[0][0], 'completada')
        self.assertNotContains(respuesta, 'class="nav-contador"')

    def test_otro_vendedor_no_puede_entregar_pedidos_ajenos(self):
        crear_usuario('otro@test.com', rol='vendedor', nombre='Otro')
        self.entrar('otro@test.com')
        self.client.post(reverse('mis_ventas'), {'accion': 'entregar', 'venta_id': self.venta})
        self.assertEqual(sql("SELECT estado FROM ventas WHERE id = %s", [self.venta])[0][0], 'pendiente')

    def test_inventario_regresa_a_la_misma_tarjeta(self):
        self.entrar('luis@test.com')
        respuesta = self.client.post(reverse('mis_ventas'), {'accion': 'sumar', 'producto_id': self.burritos})
        self.assertEqual(respuesta['Location'], f"{reverse('mis_ventas')}#producto-{self.burritos}")


class LimiteDeIntentosTests(TestCase):

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        crear_usuario('ana@test.com')

    def intentar(self, password):
        return self.client.post(reverse('login'), {'email': 'ana@test.com', 'password': password})

    def test_bloquea_despues_de_cinco_fallos(self):
        for _ in range(5):
            self.assertContains(self.intentar('mala'), 'Correo o contraseña incorrectos')
        respuesta = self.intentar(PASSWORD)                                  # ni con la correcta
        self.assertEqual(respuesta.status_code, 429)
        self.assertContains(respuesta, 'Demasiados intentos fallidos', status_code=429)

    def test_un_acceso_correcto_reinicia_el_contador(self):
        for _ in range(4):
            self.intentar('mala')
        self.assertRedirects(self.intentar(PASSWORD), reverse('catalogo'), fetch_redirect_response=False)
        self.client.get(reverse('logout'))
        for _ in range(4):
            self.intentar('mala')
        self.assertRedirects(self.intentar(PASSWORD), reverse('catalogo'), fetch_redirect_response=False)


class AdministrarUsuariosTests(TestCase):

    def setUp(self):
        self.admin = crear_usuario('admin@test.com', rol='admin', nombre='Admin')
        self.ana = crear_usuario('ana@test.com', nombre='Ana')
        self.client.post(reverse('login'), {'email': 'admin@test.com', 'password': PASSWORD})

    def accion(self, **datos):
        return self.client.post(reverse('administrar_usuarios'), datos)

    def test_cambiar_rol_y_desactivar(self):
        self.assertContains(self.accion(accion='cambiar_rol', usuario_id=self.ana, rol='vendedor'), 'Rol actualizado')
        self.assertEqual(sql("SELECT rol FROM usuarios WHERE id = %s", [self.ana])[0][0], 'vendedor')
        self.accion(accion='alternar_activo', usuario_id=self.ana)
        self.assertEqual(sql("SELECT activo FROM usuarios WHERE id = %s", [self.ana])[0][0], 0)
        self.accion(accion='alternar_activo', usuario_id=self.ana)
        self.assertEqual(sql("SELECT activo FROM usuarios WHERE id = %s", [self.ana])[0][0], 1)

    def test_no_puede_modificarse_a_si_mismo_ni_poner_roles_invalidos(self):
        self.assertContains(self.accion(accion='alternar_activo', usuario_id=self.admin), 'No puedes cambiar el rol')
        self.assertContains(self.accion(accion='cambiar_rol', usuario_id=self.ana, rol='superusuario'), 'Rol no válido')
        self.assertEqual(sql("SELECT rol, activo FROM usuarios WHERE id = %s", [self.admin])[0], ('admin', 1))

    def test_crear_valida_contrasena_y_rol(self):
        self.assertContains(self.accion(accion='crear', nombre='X', email='x@test.com', password='corta', rol='comprador'),
                            'al menos 8 caracteres')
        self.assertContains(self.accion(accion='crear', nombre='X', email='x@test.com', password='larga1234', rol='dios'),
                            'rol válido')
        self.assertContains(self.accion(accion='crear', nombre='X', email='x@test.com', password='larga1234', rol='vendedor'),
                            'Usuario creado')

    def test_solo_el_admin_entra(self):
        self.client.get(reverse('logout'))
        self.client.post(reverse('login'), {'email': 'ana@test.com', 'password': PASSWORD})
        self.assertRedirects(self.client.get(reverse('administrar_usuarios')), reverse('catalogo'),
                             fetch_redirect_response=False)

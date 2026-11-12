import shutil
import tempfile

import bcrypt
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse

PASSWORD = 'secreta123'
PNG_MINIMO = b'\x89PNG\r\n\x1a\n' + b'\x00' * 32


def sql(consulta, parametros=None):
    with connection.cursor() as cursor:
        cursor.execute(consulta, parametros or [])
        return cursor.fetchall() if cursor.description else cursor.lastrowid


def crear_usuario(email, rol='comprador', activo=1, password=PASSWORD, nombre='Prueba'):
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt(4)).decode()
    return sql(
        "INSERT INTO usuarios (nombre, email, password, rol, activo) VALUES (%s, %s, %s, %s, %s)",
        [nombre, email, password_hash, rol, activo],
    )


def crear_producto(vendedor_id, nombre='Calculadora', inventario=3):
    return sql(
        "INSERT INTO productos (vendedor_id, nombre, descripcion, precio, categoria, inventario, estado, activo) "
        "VALUES (%s, %s, 'desc', 100, 'tecnologia', %s, 'disponible', 1)",
        [vendedor_id, nombre, inventario],
    )


class BaseTest(TestCase):

    def entrar(self, email, password=PASSWORD):
        return self.client.post(reverse('login'), {'email': email, 'password': password})


class LoginTests(BaseTest):

    def test_login_toma_el_rol_de_la_base(self):
        crear_usuario('vende@test.com', rol='vendedor')

        respuesta = self.entrar('vende@test.com')

        self.assertRedirects(respuesta, reverse('catalogo'))
        self.assertEqual(self.client.session['usuario_rol'], 'vendedor')

    def test_login_no_muestra_cuentas_de_prueba(self):
        # La página es pública: no debe ofrecer cuentas ni llenar contraseñas por el usuario
        respuesta = self.client.get(reverse('login'))

        self.assertNotContains(respuesta, 'Cuentas de prueba')
        self.assertNotContains(respuesta, 'llenarPrueba')
        self.assertNotContains(respuesta, '@campusgo.com')

    def test_login_con_contrasena_incorrecta(self):
        crear_usuario('a@test.com')

        respuesta = self.entrar('a@test.com', 'otra-cosa')

        self.assertContains(respuesta, 'Correo o contraseña incorrectos')
        self.assertNotIn('usuario_id', self.client.session)

    def test_usuario_inactivo_no_entra(self):
        crear_usuario('inactivo@test.com', activo=0)

        respuesta = self.entrar('inactivo@test.com')

        self.assertNotIn('usuario_id', self.client.session)
        self.assertEqual(respuesta.status_code, 200)

    def test_paginas_privadas_piden_sesion(self):
        for nombre in ['catalogo', 'favoritos', 'mis_compras', 'perfil', 'checkout']:
            self.assertRedirects(self.client.get(reverse(nombre)), reverse('login'), fetch_redirect_response=False)

    def test_logout_cierra_la_sesion(self):
        crear_usuario('a@test.com')
        self.entrar('a@test.com')

        self.client.get(reverse('logout'))

        self.assertNotIn('usuario_id', self.client.session)


class RegistroTests(BaseTest):

    def registrar(self, **cambios):
        datos = {'nombre': 'Ana', 'email': 'ana@test.com', 'password': PASSWORD, 'password2': PASSWORD, 'rol': 'comprador'}
        datos.update(cambios)
        return self.client.post(reverse('registro'), datos)

    def test_registro_crea_cuenta_e_inicia_sesion(self):
        respuesta = self.registrar(rol='vendedor')

        self.assertRedirects(respuesta, reverse('catalogo'))
        self.assertEqual(sql("SELECT rol FROM usuarios WHERE email = 'ana@test.com'"), (('vendedor',),))
        self.assertEqual(self.client.session['usuario_rol'], 'vendedor')

    def test_no_se_puede_registrar_como_admin(self):
        respuesta = self.registrar(rol='admin')

        self.assertContains(respuesta, 'Elige si quieres comprar o vender')
        self.assertEqual(sql("SELECT COUNT(*) FROM usuarios WHERE email = 'ana@test.com'"), ((0,),))

    def test_correo_repetido(self):
        crear_usuario('ana@test.com')

        self.assertContains(self.registrar(), 'Ya existe una cuenta con ese correo')

    def test_contrasenas_distintas_o_cortas(self):
        self.assertContains(self.registrar(password2='otra-diferente'), 'no coinciden')
        self.assertContains(self.registrar(password='corta', password2='corta'), 'al menos 8')


class PerfilTests(BaseTest):

    def setUp(self):
        self.usuario_id = crear_usuario('perfil@test.com', nombre='Original')
        self.entrar('perfil@test.com')

    def test_cambiar_contrasena_pide_la_actual(self):
        self.client.post(reverse('perfil'), {
            'accion': 'password', 'password_actual': 'incorrecta',
            'password_nueva': 'nueva12345', 'password_confirmar': 'nueva12345',
        })
        self.client.get(reverse('logout'))

        self.entrar('perfil@test.com', 'nueva12345')
        self.assertNotIn('usuario_id', self.client.session)

    def test_cambiar_contrasena(self):
        self.client.post(reverse('perfil'), {
            'accion': 'password', 'password_actual': PASSWORD,
            'password_nueva': 'nueva12345', 'password_confirmar': 'nueva12345',
        })
        self.client.get(reverse('logout'))

        self.entrar('perfil@test.com', 'nueva12345')
        self.assertEqual(self.client.session['usuario_id'], self.usuario_id)

    def test_actualizar_nombre(self):
        self.client.post(reverse('perfil'), {'accion': 'datos', 'nombre': 'Nuevo nombre', 'direccion': 'Edificio B'})

        self.assertEqual(sql("SELECT nombre, direccion FROM usuarios WHERE id = %s", [self.usuario_id]), (('Nuevo nombre', 'Edificio B'),))
        self.assertEqual(self.client.session['usuario_nombre'], 'Nuevo nombre')

    def test_avatar_que_no_es_imagen_se_rechaza(self):
        falso = SimpleUploadedFile('foto.jpg', b'esto no es una imagen', content_type='image/jpeg')

        self.client.post(reverse('perfil'), {'accion': 'datos', 'nombre': 'Original', 'avatar': falso})

        self.assertEqual(sql("SELECT avatar FROM usuarios WHERE id = %s", [self.usuario_id]), ((None,),))


class FavoritosTests(BaseTest):

    def setUp(self):
        vendedor_id = crear_usuario('v@test.com', rol='vendedor')
        self.producto_id = crear_producto(vendedor_id)
        self.comprador_id = crear_usuario('c@test.com')
        self.entrar('c@test.com')

    def contar(self):
        return sql("SELECT COUNT(*) FROM favoritos WHERE usuario_id = %s", [self.comprador_id])[0][0]

    def test_un_enlace_get_no_modifica_favoritos(self):
        self.client.get(reverse('agregar_favorito', args=[self.producto_id]))
        self.assertEqual(self.contar(), 0)

    def test_agregar_y_quitar_por_post(self):
        self.client.post(reverse('agregar_favorito', args=[self.producto_id]))
        self.assertEqual(self.contar(), 1)

        self.client.post(reverse('quitar_favorito', args=[self.producto_id]))
        self.assertEqual(self.contar(), 0)


class VentasTests(BaseTest):

    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)

        self.vendedor_id = crear_usuario('v@test.com', rol='vendedor')
        self.entrar('v@test.com')

    def publicar(self, imagen, estado='disponible'):
        with override_settings(MEDIA_ROOT=self.media):
            return self.client.post(reverse('publicar_producto'), {
                'nombre': 'Libro', 'descripcion': 'Usado', 'precio': '50', 'categoria': 'libros',
                'inventario': '2', 'estado': estado, 'imagen': imagen,
            })

    def test_publicar_rechaza_archivos_que_no_son_imagen(self):
        respuesta = self.publicar(SimpleUploadedFile('virus.jpg', b'MZ\x90\x00 no soy imagen'))

        self.assertContains(respuesta, 'no parece ser una imagen')
        self.assertEqual(sql("SELECT COUNT(*) FROM productos WHERE vendedor_id = %s", [self.vendedor_id]), ((0,),))

    def test_publicar_con_imagen_valida(self):
        respuesta = self.publicar(SimpleUploadedFile('foto.png', PNG_MINIMO), estado='nuevo')

        self.assertRedirects(respuesta, reverse('mis_ventas'))
        imagen, estado = sql("SELECT imagen, estado FROM productos WHERE vendedor_id = %s", [self.vendedor_id])[0]
        self.assertTrue(imagen.startswith('uploads/productos/'))
        self.assertEqual(estado, 'disponible')  # un estado inválido se corrige

    def test_eliminar_producto_con_ventas_lo_desactiva(self):
        producto_id = crear_producto(self.vendedor_id)
        comprador_id = crear_usuario('c@test.com')
        sql("INSERT INTO ventas (comprador_id, producto_id, vendedor_id, precio_final) VALUES (%s, %s, %s, 100)",
            [comprador_id, producto_id, self.vendedor_id])

        self.client.post(reverse('mis_ventas'), {'producto_id': producto_id, 'accion': 'eliminar'})

        self.assertEqual(sql("SELECT activo, estado FROM productos WHERE id = %s", [producto_id]), ((0, 'pausado'),))

    def test_eliminar_producto_sin_ventas_lo_borra(self):
        producto_id = crear_producto(self.vendedor_id)

        self.client.post(reverse('mis_ventas'), {'producto_id': producto_id, 'accion': 'eliminar'})

        self.assertEqual(sql("SELECT COUNT(*) FROM productos WHERE id = %s", [producto_id]), ((0,),))

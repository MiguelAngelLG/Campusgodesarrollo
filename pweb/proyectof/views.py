from django.shortcuts import render, redirect
from .models import Usuarios
import bcrypt
from django.db import connection


def index(request):
    return render(request, "proyectof/index.html", {})


def login_view(request):

    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        rol = request.POST.get('rol')

        try:
            usuario = Usuarios.objects.get(
                email=email,
                rol=rol,
                activo=1
            )

            password_ok = bcrypt.checkpw(
                password.encode('utf-8'),
                usuario.password.encode('utf-8')
            )

            if password_ok:
                request.session['usuario_id'] = usuario.id
                request.session['usuario_nombre'] = usuario.nombre
                request.session['usuario_email'] = usuario.email
                request.session['usuario_rol'] = usuario.rol

                return redirect('catalogo')

            return render(request, 'proyectof/login.html', {
                'error': 'Correo, contraseña o rol incorrecto.'
            })

        except Usuarios.DoesNotExist:
            return render(request, 'proyectof/login.html', {
                'error': 'Usuario no encontrado o rol incorrecto.'
            })

    return render(request, 'proyectof/login.html')


def logout_view(request):
    request.session.flush()
    return redirect('login')


def catalogo(request):

    usuario_rol = request.session.get('usuario_rol')
    usuario_nombre = request.session.get('usuario_nombre')

    if not request.session.get('usuario_id'):
        return redirect('login')

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT 
                p.id,
                p.nombre,
                p.descripcion,
                p.precio,
                p.categoria,
                p.imagen,
                u.nombre AS vendedor_nombre
            FROM productos p
            LEFT JOIN usuarios u ON p.vendedor_id = u.id
            WHERE p.activo = 1
            ORDER BY p.creado_en DESC
        """)

        columnas = [col[0] for col in cursor.description]

        productos = [
            dict(zip(columnas, fila))
            for fila in cursor.fetchall()
        ]

    return render(request, 'proyectof/catalogo.html', {
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
        'productos': productos,
    })


def favoritos(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')
    usuario_rol = request.session.get('usuario_rol')
    usuario_nombre = request.session.get('usuario_nombre')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                f.id AS favorito_id,
                f.agregado_en,
                p.id,
                p.nombre,
                p.descripcion,
                p.precio,
                p.categoria,
                p.imagen,
                u.nombre AS vendedor_nombre
            FROM favoritos f
            INNER JOIN productos p ON f.producto_id = p.id
            LEFT JOIN usuarios u ON p.vendedor_id = u.id
            WHERE f.usuario_id = %s
            ORDER BY f.agregado_en DESC
        """, [usuario_id])

        columnas = [col[0] for col in cursor.description]
        favoritos_lista = [
            dict(zip(columnas, fila))
            for fila in cursor.fetchall()
        ]

    return render(request, "proyectof/favoritos.html", {
        "favoritos": favoritos_lista,
        "usuario_rol": usuario_rol,
        "usuario_nombre": usuario_nombre,
    })


def agregar_favorito(request, producto_id):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id
            FROM favoritos
            WHERE usuario_id = %s AND producto_id = %s
        """, [usuario_id, producto_id])

        existe = cursor.fetchone()

        if not existe:
            cursor.execute("""
                INSERT INTO favoritos
                    (usuario_id, producto_id)
                VALUES
                    (%s, %s)
            """, [usuario_id, producto_id])

    return redirect('catalogo')


def quitar_favorito(request, producto_id):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')

    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM favoritos
            WHERE usuario_id = %s AND producto_id = %s
        """, [usuario_id, producto_id])

    return redirect('favoritos')


def mis_compras(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')
    usuario_rol = request.session.get('usuario_rol')
    usuario_nombre = request.session.get('usuario_nombre')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                id,
                nombre,
                descripcion,
                categoria,
                imagen,
                precio_pagado,
                cantidad,
                fecha
            FROM compra_realizada
            WHERE comprador_id = %s
            ORDER BY fecha DESC
        """, [usuario_id])

        columnas = [col[0] for col in cursor.description]
        compras = [
            dict(zip(columnas, fila))
            for fila in cursor.fetchall()
        ]

    return render(request, 'proyectof/mis_compras.html', {
        'compras': compras,
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
    })


import json
from django.db import transaction


def checkout(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')

    if request.method == 'POST':

        cart_data = request.POST.get('cart_data')

        print("CART_DATA RECIBIDO:", cart_data)

        if not cart_data:
            return render(request, 'proyectof/checkout.html', {
                'error': 'No se recibieron productos del carrito.'
            })

        carrito = json.loads(cart_data)

        try:

            with transaction.atomic():

                with connection.cursor() as cursor:

                    for item in carrito:

                        producto_id = int(item['id'])
                        cantidad = max(1, int(item['cantidad']))

                        cursor.execute("""
                            SELECT
                                id,
                                nombre,
                                descripcion,
                                precio,
                                categoria,
                                imagen,
                                inventario,
                                activo,
                                vendedor_id
                            FROM productos
                            WHERE id = %s
                            AND activo = 1
                            FOR UPDATE
                        """, [producto_id])

                        producto = cursor.fetchone()

                        if not producto:
                            raise Exception(
                                f'Producto no disponible: {producto_id}'
                            )

                        inventario_actual = int(producto[6])

                        if inventario_actual < cantidad:
                            raise Exception(
                                f'Stock insuficiente para producto {producto_id}'
                            )

                        precio_unitario = float(producto[3])

                        precio_final = (
                            precio_unitario * cantidad
                        )

                        vendedor_id = producto[8]

                        # REGISTRO EN VENTAS
                        cursor.execute("""
                            INSERT INTO ventas
                            (
                                comprador_id,
                                producto_id,
                                vendedor_id,
                                precio_final,
                                estado
                            )
                            VALUES
                            (%s, %s, %s, %s, 'pendiente')
                        """, [
                            usuario_id,
                            producto_id,
                            vendedor_id,
                            precio_final
                        ])

                        # REGISTRO EN COMPRA_REALIZADA
                        cursor.execute("""
                            INSERT INTO compra_realizada
                            (
                                comprador_id,
                                vendedor_id,
                                nombre,
                                descripcion,
                                categoria,
                                imagen,
                                precio_pagado,
                                cantidad
                            )
                            VALUES
                            (%s, %s, %s, %s, %s, %s, %s, %s)
                        """, [
                            usuario_id,
                            vendedor_id,
                            producto[1],
                            producto[2],
                            producto[4],
                            producto[5],
                            precio_final,
                            cantidad
                        ])

                        nuevo_inventario = (
                            inventario_actual - cantidad
                        )

                        nuevo_activo = 1

                        if nuevo_inventario <= 0:
                            nuevo_activo = 0

                        # ACTUALIZAR PRODUCTO
                        cursor.execute("""
                            UPDATE productos
                            SET
                                inventario = %s,
                                activo = %s
                            WHERE id = %s
                        """, [
                            nuevo_inventario,
                            nuevo_activo,
                            producto_id
                        ])

            return redirect('mis_compras')

        except Exception as e:

            print("ERROR CHECKOUT:", e)

            return render(request, 'proyectof/checkout.html', {
                'error': str(e)
            })

    return render(request, 'proyectof/checkout.html')

import os
import uuid
from django.conf import settings


def publicar_producto(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')
    usuario_rol = request.session.get('usuario_rol')
    usuario_nombre = request.session.get('usuario_nombre')

    if usuario_rol not in ['vendedor', 'admin']:
        return redirect('catalogo')

    if request.method == 'POST':

        nombre = request.POST.get('nombre')
        descripcion = request.POST.get('descripcion')
        precio = request.POST.get('precio')
        categoria = request.POST.get('categoria')
        inventario = int(request.POST.get('inventario', 0))
        estado = request.POST.get('estado', 'disponible')

        imagen = request.FILES.get('imagen')
        imagen_ruta_db = None

        if imagen:
            extension = os.path.splitext(imagen.name)[1]
            nombre_archivo = f"prod_{uuid.uuid4().hex}{extension}"

            carpeta_destino = "/var/www/html/uploads/productos"
            ruta_final = os.path.join(carpeta_destino, nombre_archivo)

            with open(ruta_final, 'wb+') as destino:
                for chunk in imagen.chunks():
                    destino.write(chunk)

            imagen_ruta_db = f"uploads/productos/{nombre_archivo}"

        activo = 1 if inventario > 0 else 0

        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO productos
                (
                    vendedor_id,
                    nombre,
                    descripcion,
                    precio,
                    categoria,
                    imagen,
                    inventario,
                    estado,
                    activo
                )
                VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, [
                usuario_id,
                nombre,
                descripcion,
                precio,
                categoria,
                imagen_ruta_db,
                inventario,
                estado,
                activo
            ])

        return redirect('mis_ventas')

    return render(request, 'proyectof/publicar_producto.html', {
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
    })



def mis_ventas(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')
    usuario_rol = request.session.get('usuario_rol')
    usuario_nombre = request.session.get('usuario_nombre')

    if usuario_rol not in ['vendedor', 'admin']:
        return redirect('catalogo')

    if request.method == 'POST':
        producto_id = request.POST.get('producto_id')
        accion = request.POST.get('accion')

        with connection.cursor() as cursor:

            if accion == 'sumar':
                cursor.execute("""
                    UPDATE productos
                    SET inventario = inventario + 1,
                        activo = 1
                    WHERE id = %s AND vendedor_id = %s
                """, [producto_id, usuario_id])

            elif accion == 'restar':
                cursor.execute("""
                    UPDATE productos
                    SET inventario = GREATEST(inventario - 1, 0),
                        activo = CASE
                            WHEN GREATEST(inventario - 1, 0) > 0 THEN 1
                            ELSE 0
                        END
                    WHERE id = %s AND vendedor_id = %s
                """, [producto_id, usuario_id])

            elif accion == 'eliminar':
                cursor.execute("""
                    DELETE FROM productos
                    WHERE id = %s AND vendedor_id = %s
                """, [producto_id, usuario_id])

        return redirect('mis_ventas')

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                id,
                nombre,
                descripcion,
                precio,
                categoria,
                imagen,
                inventario,
                activo,
                creado_en
            FROM productos
            WHERE vendedor_id = %s
            ORDER BY creado_en DESC
        """, [usuario_id])

        columnas = [col[0] for col in cursor.description]
        productos = [
            dict(zip(columnas, fila))
            for fila in cursor.fetchall()
        ]

    return render(request, 'proyectof/mis_ventas.html', {
        'productos': productos,
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
    })

def administrar_usuarios(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')
    usuario_rol = request.session.get('usuario_rol')
    usuario_nombre = request.session.get('usuario_nombre')

    if usuario_rol != 'admin':
        return redirect('catalogo')

    mensaje = None
    error = None

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'crear':
            nombre = request.POST.get('nombre')
            email = request.POST.get('email')
            password = request.POST.get('password')
            rol = request.POST.get('rol')
            activo = request.POST.get('activo', '1')

            password_hash = bcrypt.hashpw(
                password.encode('utf-8'),
                bcrypt.gensalt()
            ).decode('utf-8')

            try:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO usuarios
                            (nombre, email, password, rol, activo)
                        VALUES
                            (%s, %s, %s, %s, %s)
                    """, [
                        nombre,
                        email,
                        password_hash,
                        rol,
                        activo
                    ])

                mensaje = 'Usuario creado correctamente.'

            except Exception as e:
                print("ERROR CREAR USUARIO:", e)
                error = 'No se pudo crear el usuario. Puede que el correo ya exista.'

        elif accion == 'eliminar':
            usuario_eliminar_id = request.POST.get('usuario_id')

            if str(usuario_eliminar_id) == str(usuario_id):
                error = 'No puedes eliminar tu propio usuario admin.'
            else:
                try:
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            DELETE FROM usuarios
                            WHERE id = %s
                        """, [usuario_eliminar_id])

                    mensaje = 'Usuario eliminado correctamente.'

                except Exception as e:
                    print("ERROR ELIMINAR USUARIO:", e)
                    error = 'No se pudo eliminar el usuario. Puede tener compras, ventas o productos relacionados.'

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                id,
                nombre,
                email,
                rol,
                activo
            FROM usuarios
            ORDER BY id DESC
        """)

        columnas = [col[0] for col in cursor.description]
        usuarios = [
            dict(zip(columnas, fila))
            for fila in cursor.fetchall()
        ]

    return render(request, 'proyectof/administrar_usuarios.html', {
        'usuarios': usuarios,
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
        'mensaje': mensaje,
        'error': error,
    })

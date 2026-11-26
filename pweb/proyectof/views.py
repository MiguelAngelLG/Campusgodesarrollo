import json
import logging
import os
import uuid

import bcrypt
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.db import connection, transaction, IntegrityError
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.urls import reverse

from recomendador.perfil import perfil_de_consumo
from recomendador.views import carrito_de_sesion, productos_activos, recomendaciones_para

from .models import Usuarios

logger = logging.getLogger(__name__)


# ---------- Utilidades ----------

EXTENSIONES_IMAGEN = {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
TAMANO_MAX_IMAGEN = 5 * 1024 * 1024  # 5 MB
LONGITUD_MIN_PASSWORD = 8
ROLES = ('comprador', 'vendedor', 'admin')


def validar_imagen(archivo):
    """Regresa un mensaje de error si el archivo no es una imagen aceptada, o None si está bien."""
    extension = os.path.splitext(archivo.name)[1].lower()

    if extension not in EXTENSIONES_IMAGEN:
        return 'La imagen debe ser JPG, PNG, GIF o WEBP.'

    if archivo.size > TAMANO_MAX_IMAGEN:
        return 'La imagen no puede pesar más de 5 MB.'

    # Revisar los primeros bytes: que el contenido sea realmente una imagen
    cabecera = archivo.read(12)
    archivo.seek(0)

    es_imagen = (
        cabecera.startswith(b'\xff\xd8\xff')                         # JPG
        or cabecera.startswith(b'\x89PNG')                           # PNG
        or cabecera.startswith(b'GIF8')                              # GIF
        or (cabecera.startswith(b'RIFF') and cabecera[8:12] == b'WEBP')  # WEBP
    )

    if not es_imagen:
        return 'El archivo no parece ser una imagen válida.'

    return None


def guardar_imagen(archivo, carpeta):
    """Guarda la imagen en MEDIA_ROOT/<carpeta>/ y regresa la ruta que se guarda en la base de datos."""
    extension = os.path.splitext(archivo.name)[1].lower()
    nombre_archivo = f"{carpeta[:4]}_{uuid.uuid4().hex}{extension}"

    carpeta_destino = os.path.join(settings.MEDIA_ROOT, carpeta)
    os.makedirs(carpeta_destino, exist_ok=True)

    with open(os.path.join(carpeta_destino, nombre_archivo), 'wb+') as destino:
        for chunk in archivo.chunks():
            destino.write(chunk)

    return f"uploads/{carpeta}/{nombre_archivo}"


def iniciar_sesion(request, usuario):
    request.session['usuario_id'] = usuario.id
    request.session['usuario_nombre'] = usuario.nombre
    request.session['usuario_email'] = usuario.email
    request.session['usuario_rol'] = usuario.rol
    request.session['usuario_avatar'] = usuario.avatar


# ---------- Cuenta ----------

def index(request):
    return render(request, "proyectof/index.html", {})


MAX_INTENTOS_LOGIN = 5
MINUTOS_BLOQUEO_LOGIN = 10


def login_view(request):

    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        # Límite de intentos por cuenta (no por IP: por el túnel de Cloudflare todas las
        # peticiones llegan desde la misma dirección local).
        clave_intentos = f'login-fallido:{email}'
        intentos = cache.get(clave_intentos, 0)
        if intentos >= MAX_INTENTOS_LOGIN:
            logger.warning("Inicio de sesión bloqueado por intentos fallidos: %s", email)
            return render(request, 'proyectof/login.html', {
                'error': f'Demasiados intentos fallidos. Espera {MINUTOS_BLOQUEO_LOGIN} minutos e inténtalo de nuevo.'
            }, status=429)

        # El correo es único: el rol se toma de la base de datos
        usuario = Usuarios.objects.filter(email=email, activo=1).first()

        if usuario and bcrypt.checkpw(password.encode('utf-8'), usuario.password.encode('utf-8')):
            cache.delete(clave_intentos)
            iniciar_sesion(request, usuario)
            return redirect('catalogo')

        cache.set(clave_intentos, intentos + 1, MINUTOS_BLOQUEO_LOGIN * 60)
        return render(request, 'proyectof/login.html', {
            'error': 'Correo o contraseña incorrectos.'
        })

    return render(request, 'proyectof/login.html')


def registro(request):

    if request.session.get('usuario_id'):
        return redirect('catalogo')

    if request.method == 'POST':
        nombre = request.POST.get('nombre', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        password2 = request.POST.get('password2', '')
        rol = request.POST.get('rol')

        error = None

        if not nombre or not email:
            error = 'Escribe tu nombre y correo.'
        elif rol not in ('comprador', 'vendedor'):
            error = 'Elige si quieres comprar o vender.'
        elif len(password) < LONGITUD_MIN_PASSWORD:
            error = f'La contraseña debe tener al menos {LONGITUD_MIN_PASSWORD} caracteres.'
        elif password != password2:
            error = 'Las contraseñas no coinciden.'
        elif Usuarios.objects.filter(email=email).exists():
            error = 'Ya existe una cuenta con ese correo.'

        if error:
            return render(request, 'proyectof/registro.html', {'error': error})

        password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO usuarios
                    (nombre, email, password, rol, activo)
                VALUES
                    (%s, %s, %s, %s, 1)
            """, [nombre, email, password_hash, rol])

        iniciar_sesion(request, Usuarios.objects.get(email=email))
        messages.success(request, f'¡Bienvenido a Campus Go, {nombre}!')
        return redirect('catalogo')

    return render(request, 'proyectof/registro.html')


def perfil(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario = Usuarios.objects.filter(id=request.session['usuario_id']).first()

    if not usuario:
        request.session.flush()
        return redirect('login')

    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'datos':
            nombre = request.POST.get('nombre', '').strip()
            direccion = request.POST.get('direccion', '').strip() or None
            avatar = request.FILES.get('avatar')
            avatar_ruta = usuario.avatar

            if not nombre:
                messages.error(request, 'El nombre no puede quedar vacío.')
                return redirect('perfil')

            if avatar:
                error = validar_imagen(avatar)
                if error:
                    messages.error(request, error)
                    return redirect('perfil')
                avatar_ruta = guardar_imagen(avatar, 'avatars')

            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE usuarios
                    SET nombre = %s, direccion = %s, avatar = %s
                    WHERE id = %s
                """, [nombre, direccion, avatar_ruta, usuario.id])

            request.session['usuario_nombre'] = nombre
            request.session['usuario_avatar'] = avatar_ruta
            messages.success(request, 'Tus datos se guardaron.')

        elif accion == 'password':
            actual = request.POST.get('password_actual', '')
            nueva = request.POST.get('password_nueva', '')
            confirmar = request.POST.get('password_confirmar', '')

            if not bcrypt.checkpw(actual.encode('utf-8'), usuario.password.encode('utf-8')):
                messages.error(request, 'La contraseña actual no es correcta.')
            elif len(nueva) < LONGITUD_MIN_PASSWORD:
                messages.error(request, f'La nueva contraseña debe tener al menos {LONGITUD_MIN_PASSWORD} caracteres.')
            elif nueva != confirmar:
                messages.error(request, 'Las contraseñas nuevas no coinciden.')
            else:
                password_hash = bcrypt.hashpw(nueva.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

                with connection.cursor() as cursor:
                    cursor.execute("""
                        UPDATE usuarios SET password = %s WHERE id = %s
                    """, [password_hash, usuario.id])

                messages.success(request, 'Tu contraseña se actualizó.')

        return redirect('perfil')

    return render(request, 'proyectof/perfil.html', {
        'usuario': usuario,
        'perfil_consumo': perfil_de_consumo(usuario.id),
    })


def logout_view(request):
    request.session.flush()
    return redirect('login')


# ---------- Catálogo y favoritos ----------

def catalogo(request):

    usuario_rol = request.session.get('usuario_rol')
    usuario_nombre = request.session.get('usuario_nombre')

    if not request.session.get('usuario_id'):
        return redirect('login')

    productos = productos_activos(request.session['usuario_id'])
    _, recomendados = recomendaciones_para(request.session['usuario_id'], productos,
                                           carrito=carrito_de_sesion(request))

    return render(request, 'proyectof/catalogo.html', {
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
        'productos': productos,
        'recomendados': recomendados,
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

    # Solo por POST (con token CSRF): un enlace no debe poder modificar datos
    if request.method != 'POST':
        return redirect('catalogo')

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

    messages.success(request, 'Agregado a favoritos ❤️')
    return redirect('catalogo')


def quitar_favorito(request, producto_id):

    if not request.session.get('usuario_id'):
        return redirect('login')

    if request.method != 'POST':
        return redirect('favoritos')

    usuario_id = request.session.get('usuario_id')

    with connection.cursor() as cursor:
        cursor.execute("""
            DELETE FROM favoritos
            WHERE usuario_id = %s AND producto_id = %s
        """, [usuario_id, producto_id])

    return redirect('favoritos')


def alternar_favorito(request, producto_id):
    """Agrega o quita un favorito sin recargar la página (lo usa campusgo.js con fetch)."""

    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return JsonResponse({'error': 'Inicia sesión.'}, status=401)
    if request.method != 'POST':
        return JsonResponse({'error': 'Solo por POST.'}, status=405)

    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM productos WHERE id = %s", [producto_id])
        if not cursor.fetchone():
            return JsonResponse({'error': 'El producto no existe.'}, status=404)

        cursor.execute(
            "DELETE FROM favoritos WHERE usuario_id = %s AND producto_id = %s", [usuario_id, producto_id])
        borrados = cursor.rowcount
        if not borrados:
            cursor.execute(
                "INSERT INTO favoritos (usuario_id, producto_id) VALUES (%s, %s)", [usuario_id, producto_id])

    return JsonResponse({'favorito': not borrados})


# ---------- Compras ----------

class ErrorCompra(Exception):
    """Una compra que no se puede completar; el mensaje se muestra tal cual al estudiante."""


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
                fecha,
                vendedor_id
            FROM compra_realizada
            WHERE comprador_id = %s
            ORDER BY fecha DESC
        """, [usuario_id])

        columnas = [col[0] for col in cursor.description]
        compras = [
            dict(zip(columnas, fila))
            for fila in cursor.fetchall()
        ]

    asignar_estado_de_entrega(usuario_id, compras)

    return render(request, 'proyectof/mis_compras.html', {
        'compras': compras,
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
    })


SEGUNDOS_MISMO_PEDIDO = 5


def asignar_estado_de_entrega(comprador_id, compras):
    """Pone compra['estado'] ('pendiente', 'completada' o 'cancelada') desde la tabla ventas.

    El checkout registra cada producto en compra_realizada y en ventas dentro de la misma
    transacción, pero las tablas no comparten un id. Se emparejan por vendedor, nombre del
    producto, importe y una diferencia de pocos segundos. Si no hay pareja, no hay estado.
    """
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT v.id, v.vendedor_id, v.precio_final, v.estado, v.fecha, p.nombre
            FROM ventas v JOIN productos p ON p.id = v.producto_id
            WHERE v.comprador_id = %s
        """, [comprador_id])
        ventas = [dict(zip(['id', 'vendedor_id', 'precio_final', 'estado', 'fecha', 'nombre'], fila))
                  for fila in cursor.fetchall()]

    usadas = set()
    for compra in compras:
        compra['estado'] = None
        for venta in ventas:
            if (venta['id'] not in usadas
                    and venta['vendedor_id'] == compra['vendedor_id']
                    and venta['nombre'] == compra['nombre']
                    and venta['precio_final'] == compra['precio_pagado']
                    and abs((venta['fecha'] - compra['fecha']).total_seconds()) <= SEGUNDOS_MISMO_PEDIDO):
                usadas.add(venta['id'])
                compra['estado'] = venta['estado']
                break


def checkout(request):

    if not request.session.get('usuario_id'):
        return redirect('login')

    usuario_id = request.session.get('usuario_id')

    if request.method == 'POST':

        cart_data = request.POST.get('cart_data')

        if not cart_data:
            return render(request, 'proyectof/checkout.html', {
                'error': 'No se recibieron productos del carrito.'
            })

        try:
            carrito = [
                (int(item['id']), max(1, int(item['cantidad'])))
                for item in json.loads(cart_data)
            ]
        except (ValueError, TypeError, KeyError):
            logger.warning("Carrito con formato inválido del usuario %s", usuario_id)
            return render(request, 'proyectof/checkout.html', {
                'error': 'Tu carrito llegó incompleto. Vuelve al catálogo y agrégalo de nuevo.'
            })

        try:

            with transaction.atomic():

                with connection.cursor() as cursor:

                    for producto_id, cantidad in carrito:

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
                            FOR UPDATE
                        """, [producto_id])

                        producto = cursor.fetchone()

                        if not producto or not producto[7]:
                            nombre = f'«{producto[1]}»' if producto else 'Un producto de tu carrito'
                            raise ErrorCompra(f'{nombre} ya no está disponible. Quítalo del carrito para continuar.')

                        nombre = producto[1]
                        inventario_actual = int(producto[6])

                        if producto[8] == usuario_id:
                            raise ErrorCompra(f'«{nombre}» es una publicación tuya; no puedes comprarla.')

                        if inventario_actual < cantidad:
                            raise ErrorCompra(
                                f'Solo quedan {inventario_actual} de «{nombre}» y pediste {cantidad}. '
                                'Ajusta la cantidad en tu carrito.'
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

            request.session['carrito_ids'] = []  # el carrito ya se compró: deja de ser hecho volátil
            messages.success(request, '¡Compra realizada! Ya aparece en tu historial.')
            return redirect('mis_compras')

        except ErrorCompra as e:
            logger.info("Compra rechazada para el usuario %s: %s", usuario_id, e)
            return render(request, 'proyectof/checkout.html', {'error': str(e)})

        except Exception:
            # Un error inesperado no debe mostrar detalles técnicos; la transacción ya se deshizo.
            logger.exception("Error inesperado en el checkout del usuario %s", usuario_id)
            return render(request, 'proyectof/checkout.html', {
                'error': 'Ocurrió un error inesperado y no se registró ninguna compra. Inténtalo de nuevo.'
            })

    return render(request, 'proyectof/checkout.html')


# ---------- Ventas ----------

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

        if estado not in ('disponible', 'pausado'):
            estado = 'disponible'

        imagen = request.FILES.get('imagen')
        imagen_ruta_db = None

        if imagen:
            error = validar_imagen(imagen)

            if error:
                return render(request, 'proyectof/publicar_producto.html', {
                    'error': error,
                    'usuario_rol': usuario_rol,
                    'usuario_nombre': usuario_nombre,
                })

            imagen_ruta_db = guardar_imagen(imagen, 'productos')

        activo = 1 if inventario > 0 and estado == 'disponible' else 0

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

        messages.success(request, 'Producto publicado.')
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

        if accion == 'entregar':
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE ventas SET estado = 'completada'
                    WHERE id = %s AND vendedor_id = %s AND estado = 'pendiente'
                """, [request.POST.get('venta_id'), usuario_id])
                if cursor.rowcount:
                    messages.success(request, 'Pedido marcado como entregado.')
            return redirect(reverse('mis_ventas') + '#pedidos')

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
                    SELECT COUNT(*) FROM ventas WHERE producto_id = %s
                """, [producto_id])

                tiene_ventas = cursor.fetchone()[0] > 0

                if tiene_ventas:
                    # Las ventas hacen referencia al producto: se desactiva para conservar el historial
                    cursor.execute("""
                        UPDATE productos
                        SET activo = 0, estado = 'pausado'
                        WHERE id = %s AND vendedor_id = %s
                    """, [producto_id, usuario_id])

                    messages.info(request, 'El producto ya tiene ventas registradas, así que se desactivó en lugar de borrarse.')
                else:
                    cursor.execute("""
                        DELETE FROM productos
                        WHERE id = %s AND vendedor_id = %s
                    """, [producto_id, usuario_id])

                    messages.success(request, 'Producto eliminado.')
                    return redirect('mis_ventas')

        # Volver a la misma tarjeta en lugar de al inicio de la página.
        return redirect(f"{reverse('mis_ventas')}#producto-{producto_id}")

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

    pedidos = pedidos_del_vendedor(usuario_id)

    return render(request, 'proyectof/mis_ventas.html', {
        'productos': productos,
        'pendientes': [p for p in pedidos if p['estado'] == 'pendiente'],
        'entregados': [p for p in pedidos if p['estado'] == 'completada'][:10],
        'usuario_rol': usuario_rol,
        'usuario_nombre': usuario_nombre,
    })


def cantidad_vendida(precio_final, precio):
    """ventas no guarda la cantidad: sale del total entre el precio (los precios no se editan)."""
    return max(1, round(float(precio_final) / float(precio))) if precio else 1


def pedidos_del_vendedor(vendedor_id):
    """Ventas recibidas por el vendedor, con el comprador y su punto de entrega."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT v.id, v.precio_final, v.estado, v.fecha,
                   p.id AS producto_id, p.nombre, p.precio, p.imagen,
                   u.nombre AS comprador_nombre, u.direccion AS punto_entrega
            FROM ventas v
            JOIN productos p ON p.id = v.producto_id
            JOIN usuarios u ON u.id = v.comprador_id
            WHERE v.vendedor_id = %s AND v.comprador_id <> v.vendedor_id
            ORDER BY v.fecha DESC, v.id DESC
            LIMIT 100
        """, [vendedor_id])
        columnas = [col[0] for col in cursor.description]
        pedidos = [dict(zip(columnas, fila)) for fila in cursor.fetchall()]

    for pedido in pedidos:
        pedido['cantidad'] = cantidad_vendida(pedido['precio_final'], pedido['precio'])
    return pedidos


# ---------- Administración ----------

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
            email = request.POST.get('email', '').strip().lower()
            password = request.POST.get('password')
            rol = request.POST.get('rol')
            activo = '0' if request.POST.get('activo') == '0' else '1'

            if not nombre or not email or rol not in ROLES:
                error = 'Completa nombre, correo y un rol válido.'
            elif len(password or '') < LONGITUD_MIN_PASSWORD:
                error = f'La contraseña debe tener al menos {LONGITUD_MIN_PASSWORD} caracteres.'
            else:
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

                except IntegrityError as e:
                    logger.warning("No se pudo crear el usuario %s: %s", email, e)
                    error = 'No se pudo crear el usuario. Puede que el correo ya exista.'

        elif accion in ('cambiar_rol', 'alternar_activo'):
            otro_id = request.POST.get('usuario_id')
            nuevo_rol = request.POST.get('rol')

            if str(otro_id) == str(usuario_id):
                error = 'No puedes cambiar el rol ni desactivar tu propia cuenta.'
            elif accion == 'cambiar_rol' and nuevo_rol not in ROLES:
                error = 'Rol no válido.'
            else:
                with connection.cursor() as cursor:
                    if accion == 'cambiar_rol':
                        cursor.execute("UPDATE usuarios SET rol = %s WHERE id = %s", [nuevo_rol, otro_id])
                        mensaje = 'Rol actualizado.'
                    else:
                        # Desactivar no borra nada: la cuenta conserva su historial pero ya no puede entrar.
                        cursor.execute("UPDATE usuarios SET activo = 1 - activo WHERE id = %s", [otro_id])
                        mensaje = 'Estado de la cuenta actualizado.'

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

                except IntegrityError as e:
                    logger.warning("No se pudo eliminar el usuario %s: %s", usuario_eliminar_id, e)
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

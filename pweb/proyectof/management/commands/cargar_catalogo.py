"""Carga el catálogo simulado: 2 vendedores y 100 productos realistas de campus.

Los datos están en proyectof/datos/catalogo_simulado.csv (vendedor A o B, categoría, nombre,
precio, inventario, descripción). Se puede correr varias veces: un vendedor se busca por correo
y un producto por vendedor y nombre, así que lo que ya existe no se duplica.

Cada producto sin imagen recibe su foto de proyectof/datos/imagenes/<slug>.jpg, copiada a
MEDIA_ROOT/productos/.

Las contraseñas de los vendedores nuevos son aleatorias. No se imprimen: se guardan en un archivo
con permisos 600 (por omisión ~/.campusgo_vendedores_simulados) para quien administra la página.

    python manage.py cargar_catalogo
"""
import csv
import os
import re
import secrets
import shutil
import unicodedata
from decimal import Decimal
from pathlib import Path

import bcrypt
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

RUTA_CSV = Path(__file__).resolve().parents[2] / 'datos' / 'catalogo_simulado.csv'
# Fotos de stock con licencia CC0 o de dominio público (ver datos/imagenes/CREDITOS.csv)
RUTA_IMAGENES = Path(__file__).resolve().parents[2] / 'datos' / 'imagenes'
CATEGORIAS = {'tecnologia', 'libros', 'comida', 'ropa', 'servicios', 'otros'}

VENDEDORES = {
    'A': {'nombre': 'TecnoPapelería Campus', 'email': 'tecnopapeleria@campusgo.test'},
    'B': {'nombre': 'Tienda del Campus', 'email': 'tiendadelcampus@campusgo.test'},
}


def slug(texto):
    """'Café de olla' → 'cafe-de-olla': nombre del archivo de su foto en datos/imagenes/."""
    texto = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode().lower()
    return re.sub('[^a-z0-9]+', '-', texto).strip('-')


def copiar_foto(nombre, carpeta=None):
    """Copia la foto del producto a MEDIA_ROOT/productos/ y regresa la ruta para la base (o None)."""
    origen = Path(carpeta or RUTA_IMAGENES) / f'{slug(nombre)}.jpg'
    if not origen.exists():
        return None
    destino = Path(settings.MEDIA_ROOT) / 'productos'
    destino.mkdir(parents=True, exist_ok=True)
    archivo = f'cata_{slug(nombre)}.jpg'
    shutil.copyfile(origen, destino / archivo)
    return f'uploads/productos/{archivo}'


def guardar_claves(ruta, claves):
    """Agrega 'correo contraseña' por línea al archivo de claves y lo deja con permisos 600."""
    with open(ruta, 'a', encoding='utf-8') as archivo:
        for email, password in claves.items():
            archivo.write(f'{email} {password}\n')
    os.chmod(ruta, 0o600)


def leer_catalogo(ruta=RUTA_CSV):
    """Lee y valida el CSV; falla con un mensaje claro si una fila no tiene sentido."""
    productos = []
    with open(ruta, encoding='utf-8', newline='') as archivo:
        for numero, fila in enumerate(csv.DictReader(archivo), start=2):
            if fila['vendedor'] not in VENDEDORES:
                raise CommandError(f'Línea {numero}: vendedor desconocido {fila["vendedor"]!r}')
            if fila['categoria'] not in CATEGORIAS:
                raise CommandError(f'Línea {numero}: categoría desconocida {fila["categoria"]!r}')
            precio = Decimal(fila['precio'])
            inventario = int(fila['inventario'])
            if precio <= 0 or inventario <= 0:
                raise CommandError(f'Línea {numero}: precio e inventario deben ser positivos')
            productos.append({**fila, 'precio': precio, 'inventario': inventario})
    return productos


class Command(BaseCommand):
    help = 'Carga 2 vendedores y el catálogo simulado de proyectof/datos/catalogo_simulado.csv'

    def add_arguments(self, parser):
        parser.add_argument(
            '--claves', default=str(Path.home() / '.campusgo_vendedores_simulados'),
            help='Archivo donde se guardan las contraseñas de los vendedores nuevos',
        )

    def handle(self, *args, **opciones):
        productos = leer_catalogo()
        claves_nuevas = {}

        with transaction.atomic(), connection.cursor() as cursor:
            ids = {}
            for clave, vendedor in VENDEDORES.items():
                cursor.execute('SELECT id FROM usuarios WHERE email = %s', [vendedor['email']])
                fila = cursor.fetchone()
                if fila:
                    ids[clave] = fila[0]
                    continue
                password = secrets.token_urlsafe(12)
                password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                cursor.execute(
                    "INSERT INTO usuarios (nombre, email, password, rol, activo) "
                    "VALUES (%s, %s, %s, 'vendedor', 1)",
                    [vendedor['nombre'], vendedor['email'], password_hash],
                )
                ids[clave] = cursor.lastrowid
                claves_nuevas[vendedor['email']] = password

            creados = fotos = 0
            for p in productos:
                vendedor_id = ids[p['vendedor']]
                cursor.execute(
                    'SELECT id, imagen FROM productos WHERE vendedor_id = %s AND nombre = %s',
                    [vendedor_id, p['nombre']],
                )
                fila = cursor.fetchone()
                if fila:
                    producto_id, imagen = fila
                else:
                    cursor.execute(
                        "INSERT INTO productos (vendedor_id, nombre, descripcion, precio, categoria, "
                        "inventario, estado, activo) VALUES (%s, %s, %s, %s, %s, %s, 'disponible', 1)",
                        [vendedor_id, p['nombre'], p['descripcion'], p['precio'], p['categoria'], p['inventario']],
                    )
                    producto_id, imagen = cursor.lastrowid, None
                    creados += 1
                if not imagen:
                    ruta = copiar_foto(p['nombre'])
                    if ruta:
                        cursor.execute('UPDATE productos SET imagen = %s WHERE id = %s', [ruta, producto_id])
                        fotos += 1

        if claves_nuevas:
            guardar_claves(Path(opciones['claves']), claves_nuevas)
            self.stdout.write(f"Contraseñas de los vendedores nuevos guardadas en {opciones['claves']}")

        self.stdout.write(self.style.SUCCESS(
            f'Vendedores: {len(ids)} ({len(claves_nuevas)} nuevos) · '
            f'productos nuevos: {creados} de {len(productos)} · fotos asignadas: {fotos}'
        ))

"""Carga compradores simulados con historiales que forman perfiles claros para el experto.

Los datos están en proyectof/datos/compras_simuladas.csv (comprador, tipo compra o favorito,
fecha, producto del catálogo simulado y cantidad). Requiere haber corrido antes cargar_catalogo.

Perfiles (ver docs/materia-ia/BITACORA.md §19):
- sistemas:       frecuente de tecnología, con un pedido de "comprados juntos" y favoritos.
- cafeteria:      frecuente de comida, con recompras (consumo recurrente).
- variado:        frecuente en tecnología y en libros, más servicios y ropa.
- primersemestre: historial corto (incertidumbre alta).
- nuevoingreso:   sin compras (arranque en frío).

Las compras se registran como en el checkout (ventas + compra_realizada), con fecha pasada.
No se descuenta inventario: es historial anterior a las existencias actuales.
Se puede correr varias veces: una compra se identifica por comprador, producto y fecha.

    python manage.py cargar_compras
"""
import csv
import secrets
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import bcrypt
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from proyectof.management.commands.cargar_catalogo import VENDEDORES, guardar_claves

RUTA_CSV = Path(__file__).resolve().parents[2] / 'datos' / 'compras_simuladas.csv'

COMPRADORES = {
    'sistemas': {'nombre': 'Estudiante de Sistemas', 'email': 'sistemas@campusgo.test'},
    'cafeteria': {'nombre': 'Estudiante de la Cafetería', 'email': 'cafeteria@campusgo.test'},
    'variado': {'nombre': 'Estudiante Variado', 'email': 'variado@campusgo.test'},
    'primersemestre': {'nombre': 'Estudiante de Primer Semestre', 'email': 'primersemestre@campusgo.test'},
    'nuevoingreso': {'nombre': 'Estudiante de Nuevo Ingreso', 'email': 'nuevoingreso@campusgo.test'},
}


def leer_compras(ruta=RUTA_CSV):
    filas = []
    with open(ruta, encoding='utf-8', newline='') as archivo:
        for numero, fila in enumerate(csv.DictReader(archivo), start=2):
            if fila['comprador'] not in COMPRADORES:
                raise CommandError(f'Línea {numero}: comprador desconocido {fila["comprador"]!r}')
            if fila['tipo'] == 'compra':
                fila['fecha'] = datetime.strptime(fila['fecha'], '%Y-%m-%d %H:%M')
                fila['cantidad'] = int(fila['cantidad'])
            elif fila['tipo'] != 'favorito':
                raise CommandError(f'Línea {numero}: tipo desconocido {fila["tipo"]!r}')
            filas.append(fila)
    return filas


class Command(BaseCommand):
    help = 'Carga compradores simulados con compras y favoritos (proyectof/datos/compras_simuladas.csv)'

    def add_arguments(self, parser):
        parser.add_argument(
            '--claves', default=str(Path.home() / '.campusgo_vendedores_simulados'),
            help='Archivo donde se guardan las contraseñas de los compradores nuevos',
        )

    def handle(self, *args, **opciones):
        filas = leer_compras()
        claves_nuevas = {}

        with transaction.atomic(), connection.cursor() as cursor:
            productos = self._catalogo_simulado(cursor)
            faltan = sorted({f['producto'] for f in filas} - set(productos))
            if faltan:
                raise CommandError(f'Productos que no están en el catálogo simulado: {faltan}. '
                                   'Corre antes cargar_catalogo.')

            ids = {}
            for clave, comprador in COMPRADORES.items():
                cursor.execute('SELECT id FROM usuarios WHERE email = %s', [comprador['email']])
                fila = cursor.fetchone()
                if fila:
                    ids[clave] = fila[0]
                    continue
                password = secrets.token_urlsafe(12)
                password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                cursor.execute(
                    "INSERT INTO usuarios (nombre, email, password, rol, activo) "
                    "VALUES (%s, %s, %s, 'comprador', 1)",
                    [comprador['nombre'], comprador['email'], password_hash],
                )
                ids[clave] = cursor.lastrowid
                claves_nuevas[comprador['email']] = password

            compras = favoritos = 0
            for f in filas:
                usuario_id = ids[f['comprador']]
                p = productos[f['producto']]
                if f['tipo'] == 'favorito':
                    cursor.execute(
                        'INSERT IGNORE INTO favoritos (usuario_id, producto_id) VALUES (%s, %s)',
                        [usuario_id, p['id']])
                    favoritos += cursor.rowcount
                    continue
                cursor.execute(
                    'SELECT 1 FROM compra_realizada WHERE comprador_id = %s AND nombre = %s AND fecha = %s',
                    [usuario_id, p['nombre'], f['fecha']])
                if cursor.fetchone():
                    continue
                importe = p['precio'] * f['cantidad']
                cursor.execute(
                    "INSERT INTO ventas (comprador_id, producto_id, vendedor_id, precio_final, estado, fecha) "
                    "VALUES (%s, %s, %s, %s, 'completada', %s)",
                    [usuario_id, p['id'], p['vendedor_id'], importe, f['fecha']])
                cursor.execute(
                    "INSERT INTO compra_realizada (comprador_id, vendedor_id, nombre, descripcion, categoria, "
                    "imagen, precio_pagado, cantidad, fecha) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    [usuario_id, p['vendedor_id'], p['nombre'], p['descripcion'], p['categoria'],
                     p['imagen'], importe, f['cantidad'], f['fecha']])
                compras += 1

        if claves_nuevas:
            guardar_claves(Path(opciones['claves']), claves_nuevas)
            self.stdout.write(f"Contraseñas de los compradores nuevos guardadas en {opciones['claves']}")

        self.stdout.write(self.style.SUCCESS(
            f'Compradores: {len(ids)} ({len(claves_nuevas)} nuevos) · compras nuevas: {compras} · '
            f'favoritos nuevos: {favoritos}'
        ))

    @staticmethod
    def _catalogo_simulado(cursor):
        """Productos de los vendedores simulados, por nombre."""
        correos = [v['email'] for v in VENDEDORES.values()]
        cursor.execute(
            "SELECT p.id, p.vendedor_id, p.nombre, p.descripcion, p.categoria, p.imagen, p.precio "
            "FROM productos p JOIN usuarios u ON u.id = p.vendedor_id WHERE u.email IN (%s, %s)", correos)
        columnas = ['id', 'vendedor_id', 'nombre', 'descripcion', 'categoria', 'imagen', 'precio']
        return {fila[2]: dict(zip(columnas, fila)) for fila in cursor.fetchall()}

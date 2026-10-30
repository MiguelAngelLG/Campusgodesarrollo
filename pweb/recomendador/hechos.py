"""Hechos del sistema experto: historial de compras limpio y productos candidatos.

Los datos se leen de la base con SQL directo y se limpian al leerlos; nunca se
modifica ni se borra nada en la base. Los criterios están explicados en
docs/recomendador/HECHOS-Y-LIMPIEZA.md.
"""
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from django.db import connection

# Dos compras iguales del mismo comprador con menos de este tiempo entre ellas
# se cuentan como un checkout repetido (ej. compras 7, 8 y 9 del muestreo).
VENTANA_DUPLICADOS = timedelta(seconds=60)

# Nombres de prueba que la heurística de es_nombre_de_prueba no detecta.
# Se escriben en minúsculas y sin acentos.
NOMBRES_PRUEBA = {'leshe shabo', 'leshe shabo2'}

VOCALES = set('aeiouy')

# Motivos de descarte, en el orden en que se revisan.
AUTOCOMPRA = 'autocompra'
NOMBRE_PRUEBA = 'nombre_prueba'
CUENTA_DEMO = 'cuenta_demo'
DUPLICADO = 'duplicado'

MOTIVOS = {
    AUTOCOMPRA: 'El comprador es el mismo vendedor',
    NOMBRE_PRUEBA: 'Producto con nombre de prueba (R4)',
    CUENTA_DEMO: 'Compra hecha por una cuenta de demostración',
    DUPLICADO: 'Checkout repetido',
}


@dataclass(frozen=True)
class Compra:
    id: int
    comprador_id: int
    vendedor_id: int
    nombre: str
    categoria: str
    cantidad: int
    importe: Decimal  # total pagado (precio_pagado ya incluye la cantidad)
    fecha: datetime


@dataclass(frozen=True)
class Producto:
    id: int
    vendedor_id: int
    nombre: str
    categoria: str
    precio: Decimal
    inventario: int


@dataclass
class Limpieza:
    compras: list = field(default_factory=list)
    descartadas: dict = field(default_factory=lambda: {motivo: [] for motivo in MOTIVOS})


def normalizar(texto):
    """Minúsculas, sin acentos y con un solo espacio entre palabras."""
    sin_acentos = unicodedata.normalize('NFKD', texto or '').encode('ascii', 'ignore').decode()
    return ' '.join(sin_acentos.lower().split())


def _parece_tecleo_al_azar(palabra):
    vocales = sum(1 for letra in palabra if letra in VOCALES)
    consonantes_seguidas = max(len(tramo) for tramo in re.split('[aeiouy]', palabra))
    if vocales == 0 or consonantes_seguidas >= 5:
        return True
    return vocales / len(palabra) <= 0.2 and consonantes_seguidas >= 4


def es_nombre_de_prueba(nombre):
    """R4: nombres sin sentido comercial ("21332", "ewrwr", "hvjhvvhjjkjb")."""
    normal = normalizar(nombre)
    if normal in NOMBRES_PRUEBA:
        return True
    if not re.search('[a-z]', normal):
        return True
    palabras = [p for p in re.findall('[a-z]+', normal) if len(p) >= 4]
    return bool(palabras) and all(_parece_tecleo_al_azar(p) for p in palabras)


def _consulta(sql, parametros=None):
    with connection.cursor() as cursor:
        cursor.execute(sql, parametros or [])
        return cursor.fetchall()


def compras_registradas(comprador_id=None):
    sql = (
        "SELECT id, comprador_id, vendedor_id, nombre, categoria, cantidad, precio_pagado, fecha "
        "FROM compra_realizada"
    )
    parametros = []
    if comprador_id is not None:
        sql += " WHERE comprador_id = %s"
        parametros.append(comprador_id)
    filas = _consulta(sql + " ORDER BY fecha, id", parametros)
    return [
        Compra(id, comprador, vendedor, nombre, categoria or 'otros', cantidad, importe, fecha)
        for id, comprador, vendedor, nombre, categoria, cantidad, importe, fecha in filas
    ]


def cuentas_demo():
    """Usuarios de demostración: comparten hash de contraseña con otra cuenta o se llaman "test"."""
    usuarios = _consulta("SELECT id, nombre, password FROM usuarios")
    repetidos = Counter(password for _, _, password in usuarios)
    return {
        id for id, nombre, password in usuarios
        if repetidos[password] > 1 or 'test' in normalizar(nombre).split()
    }


def limpiar(compras, demo=frozenset(), excluir_demo=False):
    """Separa las compras útiles de las que son ruido, guardando el motivo de cada descarte."""
    resultado = Limpieza()
    ultima_igual = {}

    for compra in sorted(compras, key=lambda c: (c.fecha, c.id)):
        clave = (compra.comprador_id, normalizar(compra.nombre), compra.cantidad, compra.importe)
        anterior = ultima_igual.get(clave)
        ultima_igual[clave] = compra.fecha

        if compra.comprador_id == compra.vendedor_id:
            motivo = AUTOCOMPRA
        elif es_nombre_de_prueba(compra.nombre):
            motivo = NOMBRE_PRUEBA
        elif excluir_demo and compra.comprador_id in demo:
            motivo = CUENTA_DEMO
        elif anterior is not None and compra.fecha - anterior <= VENTANA_DUPLICADOS:
            motivo = DUPLICADO
        else:
            resultado.compras.append(compra)
            continue
        resultado.descartadas[motivo].append(compra)

    return resultado


def historial(usuario_id):
    """Historial limpio de un usuario. Aquí no se excluyen las cuentas demo: es su propio historial."""
    return limpiar(compras_registradas(usuario_id)).compras


def productos_candidatos():
    """Productos que se pueden recomendar: activos, disponibles, con inventario (R3) y sin nombre de prueba (R4)."""
    filas = _consulta(
        "SELECT id, vendedor_id, nombre, categoria, precio, inventario FROM productos "
        "WHERE activo = 1 AND estado = 'disponible' AND inventario > 0 ORDER BY id"
    )
    return [Producto(*fila) for fila in filas if not es_nombre_de_prueba(fila[2])]

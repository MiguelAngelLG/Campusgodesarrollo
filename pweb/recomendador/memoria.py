"""Memoria de trabajo: convierte los datos de la base en hechos para el motor.

Hechos persistentes (de la base):
    categoria(P, C)  precio(P, X)  inventario(P, N)  estado(P, E)  activo(P, 0/1)
    vendedor(P, V)   nombre_prueba(P)   favorito(U, P)   comprados_juntos(P, Q)   popular(P)
Hechos del estudiante (de su historial limpio y su perfil):
    compra(U, IdCompra, Categoria, P)   dominante(U, C)   ticket_promedio(U, T)
    compra_franja(U, IdCompra, P, Franja)   (R23: a qué hora del día compra)
Hechos volátiles (del momento de la consulta; si cambian, no cambia ninguna regla):
    franja_actual(Franja)   mañana · mediodía · tarde · noche
    en_carrito(U, P)        lo que tiene en el carrito ahora (sesión, no la base)

Las compras ya llegan limpias (R01 autocompras, R02 duplicados, R18 nombres de prueba) y el
perfil ya trae R04 (dominante) y R11 (peso de las frecuentes).
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import connection

from recomendador import hechos
from recomendador.perfil import construir_perfil

MAX_POPULARES = 5
SIN_PRODUCTO = 'sin_producto'  # compra cuyo producto ya no se puede identificar en el catálogo

# Franjas del día en el campus (hora de inicio, nombre). La noche va de las 20 a las 6.
FRANJAS = [(6, 'mañana'), (11, 'mediodía'), (15, 'tarde'), (20, 'noche')]


def franja_de(hora):
    """Hora (0–23) → franja del día."""
    nombre = 'noche'
    for inicio, franja in FRANJAS:
        if hora >= inicio:
            nombre = franja
    return nombre


def ahora_local():
    """Hora actual en la zona del campus (settings.ZONA_CAMPUS, Tijuana)."""
    return datetime.now(ZoneInfo(settings.ZONA_CAMPUS))


@dataclass
class Memoria:
    usuario_id: int
    productos: dict = field(default_factory=dict)  # id → dict con nombre, categoria, precio…
    perfil: object = None
    popularidad: Counter = field(default_factory=Counter)
    franja_actual: str = ''
    carrito: list = field(default_factory=list)  # ids de producto en el carrito (hecho volátil)


def _catalogo():
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, vendedor_id, nombre, categoria, precio, inventario, estado, activo FROM productos")
        columnas = ['id', 'vendedor_id', 'nombre', 'categoria', 'precio', 'inventario', 'estado', 'activo']
        return {fila[0]: dict(zip(columnas, fila)) for fila in cursor.fetchall()}


def _favoritos(usuario_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT producto_id FROM favoritos WHERE usuario_id = %s", [usuario_id])
        return [fila[0] for fila in cursor.fetchall()]


def _indice_por_nombre(productos):
    """compra_realizada guarda el nombre, no el id: se identifica por vendedor + nombre."""
    indice = {}
    for p in sorted(productos.values(), key=lambda p: p['id']):
        indice.setdefault((p['vendedor_id'], hechos.normalizar(p['nombre'])), p['id'])
    return indice


def cargar_memoria(motor, usuario_id, ocultar=frozenset(), ahora=None, carrito=frozenset()):
    """Carga los hechos al motor. `ocultar` son ids de compra que se ignoran, como si no hubieran
    ocurrido: lo usa la evaluación (manage.py evaluar) para esconder una compra y ver si el
    experto la habría recomendado. `ahora` es la hora de la consulta (por omisión, la actual) y
    `carrito` los ids de producto que tiene en el carrito en este momento."""
    memoria = Memoria(usuario_id, productos=_catalogo())
    # Hechos volátiles: la franja del día de la consulta y lo que hay en el carrito.
    memoria.franja_actual = franja_de((ahora or ahora_local()).hour)
    motor.hecho('franja_actual', memoria.franja_actual)
    memoria.carrito = sorted(p for p in carrito if p in memoria.productos)
    for producto in memoria.carrito:
        motor.hecho('en_carrito', usuario_id, producto)
    indice = _indice_por_nombre(memoria.productos)

    def producto_de(compra):
        return indice.get((compra.vendedor_id, hechos.normalizar(compra.nombre)), SIN_PRODUCTO)

    # Catálogo completo: los vetos deciden qué no se recomienda.
    for p in memoria.productos.values():
        motor.hecho('categoria', p['id'], p['categoria'] or 'otros')
        motor.hecho('precio', p['id'], p['precio'])
        motor.hecho('inventario', p['id'], p['inventario'])
        motor.hecho('estado', p['id'], p['estado'])
        motor.hecho('activo', p['id'], int(p['activo'] or 0))
        motor.hecho('vendedor', p['id'], p['vendedor_id'])
        if hechos.es_nombre_de_prueba(p['nombre']):
            motor.hecho('nombre_prueba', p['id'])

    # Compras de todo el campus (limpias): comprados juntos y popularidad.
    por_pedido = defaultdict(set)
    for compra in hechos.limpiar(hechos.compras_registradas()).compras:
        if compra.id in ocultar:
            continue
        producto = producto_de(compra)
        if producto == SIN_PRODUCTO:
            continue
        memoria.popularidad[producto] += 1
        por_pedido[(compra.comprador_id, compra.fecha)].add(producto)
    juntos = {(a, b) for pedido in por_pedido.values() for a in pedido for b in pedido if a != b}
    for a, b in sorted(juntos):
        motor.hecho('comprados_juntos', a, b)
    for producto, _ in memoria.popularidad.most_common(MAX_POPULARES):
        motor.hecho('popular', producto)

    # Hechos del estudiante.
    historial = [c for c in hechos.historial(usuario_id) if c.id not in ocultar]
    for compra in historial:
        motor.hecho('compra', usuario_id, compra.id, compra.categoria, producto_de(compra))
        # La base devuelve la hora local del campus (MariaDB en la zona de Tijuana): se usa tal cual.
        motor.hecho('compra_franja', usuario_id, compra.id, producto_de(compra), franja_de(compra.fecha.hour))
    for producto in _favoritos(usuario_id):
        motor.hecho('favorito', usuario_id, producto)

    memoria.perfil = construir_perfil(usuario_id, historial)
    if not memoria.perfil.vacio:
        motor.hecho('dominante', usuario_id, memoria.perfil.dominante.categoria)
        motor.hecho('ticket_promedio', usuario_id, memoria.perfil.ticket_promedio)
    return memoria

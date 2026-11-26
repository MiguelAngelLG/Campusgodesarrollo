"""Sistema experto: consulta al motor, ordena (R16) y explica cada recomendación.

    inferir(usuario_id)              → recomendaciones con sus reglas y su porqué
    por_que_no(usuario_id, producto) → qué regla impide recomendar un producto (pregunta de MYCIN)

Arquitectura por capas (docs/CONTEXTO_MAESTRO.md §8):
    01 hechos   → memoria.py
    02 experto  → base_conocimiento.py + motor.py
    03 ranking  → aquí: R16 (Bayes) y R09 (fuera de rango)
"""
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from recomendador.base_conocimiento import CATEGORIAS, REGLAS, cargar_conocimiento
from recomendador.memoria import cargar_memoria
from recomendador.motor import Motor, variables
from recomendador.perfil import NOMBRES_CATEGORIA

MAX_RECOMENDACIONES = 5
BONO_POR_REGLA = 0.5          # cada regla extra que impulsa el mismo producto suma evidencia
FACTOR_FUERA_DE_RANGO = 0.5   # R09 baja el puntaje, no veta
FRACCION_POR_CATEGORIA_NUM, FRACCION_POR_CATEGORIA_DEN = 3, 5  # R22: a lo más 3 de cada 5 lugares

P, R, D, C, X = variables('P R D C X')


@dataclass
class Recomendacion:
    producto_id: int
    nombre: str
    categoria: str
    precio: Decimal
    reglas: list = field(default_factory=list)   # IDs, de mayor a menor prioridad
    razones: list = field(default_factory=list)  # una frase por regla
    puntaje: float = 0.0
    probabilidad: float = 0.0                    # P(compra | categoría), R16
    confianza: str = 'media'


@dataclass
class Inferencia:
    usuario_id: int
    diagnosticos: list = field(default_factory=list)   # (regla, texto)
    recomendaciones: list = field(default_factory=list)
    traza: list = None
    memoria: object = None


def _nombre_categoria(categoria):
    return NOMBRES_CATEGORIA.get(categoria, categoria).split(' ', 1)[-1]


def _dato_legible(dato, memoria):
    if isinstance(dato, int) and dato in memoria.productos:
        return memoria.productos[dato]['nombre']
    if dato in CATEGORIAS:
        return _nombre_categoria(dato)
    return dato if isinstance(dato, str) else ''


def preparar(usuario_id, ocultar=frozenset(), ahora=None, carrito=frozenset()):
    motor = Motor()
    cargar_conocimiento(motor)
    memoria = cargar_memoria(motor, usuario_id, ocultar, ahora, carrito)
    return motor, memoria


def probabilidad_bayes(perfil, categoria):
    """R16: P(compra | categoría) con suavizado de Laplace sobre el historial del estudiante."""
    compras = {c.categoria: c.compras for c in perfil.categorias}
    return (compras.get(categoria, 0) + 1) / (perfil.total_compras + len(CATEGORIAS))


def _diagnosticos(motor, memoria):
    u = memoria.usuario_id
    resultado = []
    if motor.se_cumple(('arranque_en_frio', u)):
        resultado.append(('R05', REGLAS['R05'].explicar()))
    if motor.se_cumple(('historial_corto', u)):
        resultado.append(('R06', REGLAS['R06'].explicar()))
    if memoria.perfil.dominante:
        resultado.append(('R04', REGLAS['R04'].explicar(_nombre_categoria(memoria.perfil.dominante.categoria))))
    for categoria in sorted({s['C'] for s in motor.consultar(('frecuente', u, C))}):
        resultado.append(('R03', REGLAS['R03'].explicar(_nombre_categoria(categoria))))
    for producto in sorted({s['P'] for s in motor.consultar(('interes_explicito', u, P))}):
        resultado.append(('R07', REGLAS['R07'].explicar(_dato_legible(producto, memoria))))
    for producto in sorted({s['P'] for s in motor.consultar(('recurrente', u, P))}):
        resultado.append(('R08', REGLAS['R08'].explicar(_dato_legible(producto, memoria))))
    franja = memoria.franja_actual
    for producto in sorted({s['P'] for s in motor.consultar(('habito_horario', u, P, franja))},
                           key=str):
        resultado.append(('R23', f'Sueles comprar {_dato_legible(producto, memoria)} a esta hora ({franja})'))
    return resultado


def inferir(usuario_id, maximo=MAX_RECOMENDACIONES, trazar=False, ocultar=frozenset(), ahora=None,
            carrito=frozenset()):
    motor, memoria = preparar(usuario_id, ocultar, ahora, carrito)
    inferencia = Inferencia(usuario_id, memoria=memoria)
    inferencia.diagnosticos = _diagnosticos(motor, memoria)

    # Consulta principal: recomendable(U, P, R, D). Varias soluciones para el mismo P se juntan
    # en una sola recomendación con todas sus razones (como setof/3).
    por_producto = defaultdict(dict)
    for solucion in motor.consultar(('recomendable', usuario_id, P, R, D), trazar=trazar):
        por_producto[solucion['P']].setdefault(solucion['R'], solucion['D'])
    inferencia.traza = motor.traza

    poco_historial = any(regla in ('R05', 'R06') for regla, _ in inferencia.diagnosticos)
    for producto_id, reglas in por_producto.items():
        datos = memoria.productos[producto_id]
        ids = sorted(reglas, key=lambda r: (-REGLAS[r].nivel, r))
        rec = Recomendacion(
            producto_id=producto_id,
            nombre=datos['nombre'],
            categoria=datos['categoria'],
            precio=datos['precio'],
            reglas=ids,
            razones=[REGLAS[r].explicar(_dato_legible(reglas[r], memoria)) for r in ids],
        )
        # R16: el puntaje base es la probabilidad bayesiana de la categoría; cada regla extra que
        # llega al mismo producto suma evidencia.
        rec.probabilidad = probabilidad_bayes(memoria.perfil, rec.categoria)
        rec.puntaje = rec.probabilidad * (1 + BONO_POR_REGLA * (len(ids) - 1))
        if motor.se_cumple(('fuera_de_rango', usuario_id, producto_id)):  # R09
            rec.puntaje *= FACTOR_FUERA_DE_RANGO
            rec.reglas.append('R09')
            rec.razones.append(REGLAS['R09'].explicar())
        rec.puntaje += memoria.popularidad[producto_id] / 1000  # desempate por popularidad
        rec.confianza = 'baja' if poco_historial else ('alta' if len(ids) >= 2 else 'media')
        inferencia.recomendaciones.append(rec)

    inferencia.recomendaciones.sort(key=lambda r: (-r.puntaje, r.producto_id))
    inferencia.recomendaciones = repartir(inferencia.recomendaciones, maximo)
    return inferencia


def repartir(ordenadas, maximo):
    """R22 (cupo): una categoría ocupa a lo más el 60 % de los lugares (3 de 5) mientras haya
    candidatos de otras categorías; los lugares que sobren se llenan en el orden de R16."""
    cupo = max(1, (maximo * FRACCION_POR_CATEGORIA_NUM) // FRACCION_POR_CATEGORIA_DEN)
    elegidas, por_categoria = [], defaultdict(int)
    for rec in ordenadas:
        if len(elegidas) == maximo:
            break
        if por_categoria[rec.categoria] < cupo:
            elegidas.append(rec)
            por_categoria[rec.categoria] += 1
    for rec in ordenadas:  # si no hubo suficiente variedad, se completa con las mejores restantes
        if len(elegidas) == maximo:
            break
        if rec not in elegidas:
            elegidas.append(rec)
    return sorted(elegidas, key=lambda r: (-r.puntaje, r.producto_id))


def candidatos_aprobados(usuario_id, carrito=frozenset()):
    """Productos que ningún veto bloquea (R17, R18, R19, R21, R25). Es la lista que puede usar la IA (R20)."""
    motor, memoria = preparar(usuario_id, carrito=carrito)
    return [
        datos for producto_id, datos in sorted(memoria.productos.items())
        if not motor.se_cumple(('vetado', usuario_id, producto_id, '_'))
    ]


def por_que_no(usuario_id, producto_id, carrito=frozenset()):
    """Explica por qué un producto no se recomienda: los vetos que lo bloquean o la falta de impulso."""
    motor, memoria = preparar(usuario_id, carrito=carrito)
    if producto_id not in memoria.productos:
        return [('—', 'Ese producto no existe en el catálogo.')]
    vetos = sorted({s['R'] for s in motor.consultar(('vetado', usuario_id, producto_id, R))})
    if vetos:
        return [(r, REGLAS[r].explicar()) for r in vetos]
    if not motor.se_cumple(('impulsa', usuario_id, producto_id, R, D)):
        return [('—', 'Ninguna regla lo impulsa: no coincide con tu categoría principal, tus favoritos, '
                      'tus pedidos ni tus compras frecuentes.')]
    return [('—', 'Sí se puede recomendar; quizá quedó fuera de los primeros lugares del orden (R16).')]

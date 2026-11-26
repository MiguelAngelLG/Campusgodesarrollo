"""Interfaz del sistema experto: "Recomendado para ti" y la página "Para ti" con su explicación."""
import logging

from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from recomendador import ia
from recomendador.busqueda import buscar
from recomendador.experto import inferir, por_que_no
from recomendador.perfil import NOMBRES_CATEGORIA

logger = logging.getLogger(__name__)

MAX_EN_CATALOGO = 4
SEGUNDOS_CACHE_IA = 30 * 60  # la sugerencia de la IA se guarda media hora por estudiante
SIMBOLOS = {'CALL': '→', 'EXIT': '✔', 'FAIL': '✘', 'REDO': '↺', 'REGLA': '⇒'}
MAX_LINEAS_ARBOL = 250


def productos_activos(usuario_id=None):
    """Los datos que usan las tarjetas del catálogo; es_favorito es del usuario indicado."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.id, p.nombre, p.descripcion, p.precio, p.categoria, p.imagen,
                   p.inventario, p.vendedor_id,
                   u.nombre AS vendedor_nombre,
                   (f.id IS NOT NULL) AS es_favorito
            FROM productos p
            LEFT JOIN usuarios u ON p.vendedor_id = u.id
            LEFT JOIN favoritos f ON f.producto_id = p.id AND f.usuario_id = %s
            WHERE p.activo = 1
            ORDER BY p.creado_en DESC
        """, [usuario_id])
        columnas = [col[0] for col in cursor.description]
        return [dict(zip(columnas, fila)) for fila in cursor.fetchall()]


def recomendaciones_para(usuario_id, productos, maximo=MAX_EN_CATALOGO, trazar=False):
    """Corre el sistema experto y arma las tarjetas. Si algo falla, regresa (None, []): la página sigue."""
    try:
        inferencia = inferir(usuario_id, maximo=maximo, trazar=trazar)
    except Exception:
        logger.exception('El sistema experto falló para el usuario %s', usuario_id)
        return None, []

    por_id = {p['id']: p for p in productos}
    tarjetas = []
    for rec in inferencia.recomendaciones:
        if rec.producto_id not in por_id:
            continue
        tarjetas.append({
            **por_id[rec.producto_id],
            'razones': list(zip(rec.reglas, rec.razones)),
            'confianza': rec.confianza,
            'puntaje': rec.puntaje,
            'probabilidad': rec.probabilidad,
        })
    return inferencia, tarjetas


def para_ti(request):
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return redirect('login')

    productos = productos_activos(usuario_id)
    ver_arbol = request.GET.get('arbol') == '1'
    inferencia, tarjetas = recomendaciones_para(usuario_id, productos, maximo=8, trazar=ver_arbol)

    arbol = []
    if inferencia and ver_arbol and inferencia.traza:
        eventos = [e for e in inferencia.traza if e.profundidad <= 2]
        arbol = [
            {'sangria': '  ' * e.profundidad, 'simbolo': SIMBOLOS[e.puerto], 'puerto': e.puerto,
             'regla': e.regla, 'meta': e.meta}
            for e in eventos[:MAX_LINEAS_ARBOL]
        ]

    respuesta_por_que_no, producto_consultado = None, None
    if request.GET.get('producto', '').isdigit():
        producto_id = int(request.GET['producto'])
        producto_consultado = next((p for p in productos if p['id'] == producto_id), None)
        try:
            respuesta_por_que_no = por_que_no(usuario_id, producto_id)
        except Exception:
            logger.exception('Falló "¿por qué no?" para el usuario %s', usuario_id)

    busqueda = busqueda_a_estrella(usuario_id)

    recomendados = {t['id'] for t in tarjetas}
    return render(request, 'recomendador/para_ti.html', {
        'inferencia': inferencia,
        'tarjetas': tarjetas,
        'otros_productos': [p for p in productos if p['id'] not in recomendados],
        'producto_consultado': producto_consultado,
        'respuesta_por_que_no': respuesta_por_que_no,
        'arbol': arbol,
        'arbol_recortado': inferencia and inferencia.traza and len(inferencia.traza) > len(arbol),
        'ver_arbol': ver_arbol,
        'nombres_categoria': NOMBRES_CATEGORIA,
        'busqueda': busqueda,
        'ia_configurada': ia.ia_configurada(),
        'ia_modelo': ia.descripcion_modelo(),
    })


def sugerencia_ia(request):
    """JSON con la sugerencia de la IA para el estudiante (botón de "Para ti").

    Se pide aparte porque la IA tarda varios segundos. La IA solo elige entre los candidatos que
    aprobó el experto (R20). El resultado se guarda en caché media hora; ?nuevo=1 lo vuelve a pedir.
    Nunca rompe la página: los errores regresan {"estado": "error", ...}.
    """
    usuario_id = request.session.get('usuario_id')
    if not usuario_id:
        return JsonResponse({'estado': 'sin_sesion'}, status=401)

    clave = f'ia_para_ti_{usuario_id}'
    if request.GET.get('nuevo') != '1':
        guardada = cache.get(clave)
        if guardada:
            return JsonResponse({**guardada, 'en_cache': True})

    try:
        resultado = ia.recomendar_con_ia(usuario_id)
    except ia.IANoConfigurada:
        return JsonResponse({'estado': 'no_configurada',
                             'mensaje': 'La IA no está configurada en este servidor.'})
    except ia.ErrorIA as error:
        logger.warning('La IA falló para el usuario %s: %s', usuario_id, error)
        return JsonResponse({'estado': 'error', 'mensaje': f'{error} El sistema experto sigue funcionando.'})
    except Exception:
        logger.exception('Error inesperado al pedir la sugerencia de la IA para el usuario %s', usuario_id)
        return JsonResponse({'estado': 'error', 'mensaje': 'La IA no respondió. El sistema experto sigue funcionando.'})

    productos = {p['id']: p for p in productos_activos(usuario_id)}
    datos = {
        'estado': 'ok',
        'modelo': resultado.modelo,
        'resumen': resultado.resumen_perfil,
        'descartadas': len(resultado.descartadas),
        'generado': timezone.localtime().strftime('%H:%M'),
        'recomendaciones': [
            {
                'id': r.producto.id,
                'nombre': r.producto.nombre,
                'categoria': NOMBRES_CATEGORIA.get(r.producto.categoria, r.producto.categoria),
                'precio': str(r.producto.precio),
                'imagen': f"/{productos[r.producto.id]['imagen']}" if productos.get(r.producto.id, {}).get('imagen') else '',
                'inventario': r.producto.inventario,
                'razon': r.razon,
                'confianza': r.confianza,
            }
            for r in resultado.recomendaciones
        ],
    }
    cache.set(clave, datos, SEGUNDOS_CACHE_IA)
    return JsonResponse({**datos, 'en_cache': False})


def busqueda_a_estrella(usuario_id, k=5):
    """Rutas A* listas para la plantilla, o None si la búsqueda falla (la página sigue)."""
    try:
        grafo, resultado = buscar(usuario_id, k)
    except Exception:
        logger.exception('La búsqueda A* falló para el usuario %s', usuario_id)
        return None
    return {
        'rutas': [
            {'pasos': [grafo.nombre(n) for n in ruta.nodos], 'costo': ruta.costo}
            for ruta in resultado.rutas
        ],
        'expansiones': [
            {'orden': e.orden, 'nodo': grafo.nombre(e.nodo), 'g': e.g, 'h': e.h,
             'f': round(e.g + e.h, 4), 'abiertos': e.abiertos, 'es_meta': e.es_meta}
            for e in resultado.expansiones
        ],
        'total_nodos': resultado.total_nodos,
    }

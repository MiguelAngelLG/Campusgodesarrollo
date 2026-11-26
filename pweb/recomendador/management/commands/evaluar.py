"""Evaluación del recomendador (etapa 8 y objetivo 7 del anteproyecto).

Para cada estudiante mide las 5 recomendaciones del sistema experto:

- coherencia: % de recomendaciones en categorías donde ya compró (o, en arranque en frío, que
  vengan de lo más comprado del campus);
- dominante: % en su categoría dominante;
- repetidas: productos ya comprados que no son de consumo (deben ser 0 por R21);
- explicadas: % con al menos una razón (módulo de explicación);
- categorías distintas (variedad).

Prueba de retención ("leave-one-out"): esconde cada compra del estudiante, una a la vez, vuelve
a inferir y revisa si la categoría (acierto de categoría) o el producto escondido (acierto de
producto) aparecen entre las 5 recomendaciones. Se hace con estudiantes de 2 compras o más.

Con --ia también pide la sugerencia de la IA (lenta: hasta un minuto por estudiante) y la
compara con la del experto: coherencia, coincidencias y descartes de R20.

    python manage.py evaluar --simulados
    python manage.py evaluar 28 29 --ia --markdown ../docs/recomendador/evaluacion.md
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from recomendador import hechos, ia
from recomendador.experto import inferir
from recomendador.memoria import SIN_PRODUCTO, ahora_local

K = 5
CONSUMO = {'comida', 'servicios'}


def _porcentaje(parte, total):
    return round(100 * parte / total) if total else None


def medir(recomendaciones, historial, dominante, arranque_en_frio, reglas_por_rec=None):
    """Métricas de una lista de recomendaciones [(producto_id, nombre, categoria)]."""
    categorias_compradas = {c.categoria for c in historial}
    comprados = {hechos.normalizar(c.nombre) for c in historial}
    n = len(recomendaciones)
    if arranque_en_frio:
        coherentes = sum(1 for reglas in (reglas_por_rec or []) if 'R15' in reglas)
    else:
        coherentes = sum(1 for _, _, cat in recomendaciones if cat in categorias_compradas)
    return {
        'n': n,
        'coherencia': _porcentaje(coherentes, n),
        'dominante': _porcentaje(sum(1 for _, _, cat in recomendaciones if cat == dominante), n)
        if dominante else None,
        'repetidas': sum(1 for _, nombre, cat in recomendaciones
                         if hechos.normalizar(nombre) in comprados and cat not in CONSUMO),
        'categorias': len({cat for _, _, cat in recomendaciones}),
    }


def retencion(usuario_id, historial, ahora=None):
    """Esconde cada compra, una a la vez, y revisa si el experto la habría recomendado entre las K.

    Regresa cuántas compras escondidas acertó por categoría y por producto.
    """
    if len(historial) < 2:
        return None
    aciertos_categoria = aciertos_producto = 0
    for compra in historial:
        inferencia = inferir(usuario_id, maximo=K, ocultar=frozenset({compra.id}), ahora=ahora)
        escondido = next((pid for pid, p in sorted(inferencia.memoria.productos.items())
                          if p['vendedor_id'] == compra.vendedor_id
                          and hechos.normalizar(p['nombre']) == hechos.normalizar(compra.nombre)), SIN_PRODUCTO)
        aciertos_categoria += any(r.categoria == compra.categoria for r in inferencia.recomendaciones)
        aciertos_producto += any(r.producto_id == escondido for r in inferencia.recomendaciones)
    return {'pruebas': len(historial), 'categoria': aciertos_categoria, 'producto': aciertos_producto}


def evaluar_usuario(usuario_id, con_ia=False, ahora=None):
    inferencia = inferir(usuario_id, maximo=K, ahora=ahora)
    historial = hechos.historial(usuario_id)
    perfil = inferencia.memoria.perfil
    dominante = perfil.dominante.categoria if perfil.dominante else None
    frio = any(r == 'R05' for r, _ in inferencia.diagnosticos)
    recs = [(r.producto_id, r.nombre, r.categoria) for r in inferencia.recomendaciones]

    fila = {
        'usuario': f'Usuario_{usuario_id}',
        'compras': perfil.total_compras,
        'diagnostico': ', '.join(dict.fromkeys(r for r, _ in inferencia.diagnosticos)),
        'experto': medir(recs, historial, dominante, frio, [r.reglas for r in inferencia.recomendaciones]),
        'explicadas': _porcentaje(sum(1 for r in inferencia.recomendaciones if r.razones), len(recs)),
        'recomendados': [nombre for _, nombre, _ in recs],
        'retencion': retencion(usuario_id, historial, ahora),
        'ia': None,
    }
    if con_ia:
        try:
            resultado = ia.recomendar_con_ia(usuario_id, K)
        except (ia.IANoConfigurada, ia.ErrorIA) as error:
            fila['ia'] = {'error': str(error)}
        else:
            recs_ia = [(r.producto.id, r.producto.nombre, r.producto.categoria) for r in resultado.recomendaciones]
            populares = {p for p, _ in inferencia.memoria.popularidad.most_common(K)}
            metricas = medir(recs_ia, historial, dominante, frio,
                             [['R15'] if p in populares else [] for p, _, _ in recs_ia])
            ids_experto = {p for p, _, _ in recs}
            fila['ia'] = {
                **metricas,
                'modelo': resultado.modelo,
                'coinciden': sum(1 for p, _, _ in recs_ia if p in ids_experto),
                'descartadas_r20': len(resultado.descartadas),
                'recomendados': [nombre for _, nombre, _ in recs_ia],
            }
    return fila


def usuarios_simulados():
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM usuarios WHERE rol = 'comprador' AND email LIKE %s ORDER BY id",
                       ['%@campusgo.test'])
        return [fila[0] for fila in cursor.fetchall()]


def _v(valor, sufijo='%'):
    return '—' if valor is None else f'{valor}{sufijo}'


def _aciertos(retencion_usuario, tipo):
    if retencion_usuario is None:
        return '—'
    return f"{retencion_usuario[tipo]} de {retencion_usuario['pruebas']}"


def tabla_markdown(filas):
    lineas = [
        '| Estudiante | Compras | Diagnóstico | Coherencia | Dominante | Repetidas | Explicadas | Categorías | Retención: categoría | Retención: producto |',
        '|---|---|---|---|---|---|---|---|---|---|',
    ]
    for f in filas:
        e, r = f['experto'], f['retencion']
        lineas.append(
            f"| {f['usuario']} | {f['compras']} | {f['diagnostico']} | {_v(e['coherencia'])} | {_v(e['dominante'])} "
            f"| {e['repetidas']} | {_v(f['explicadas'])} | {e['categorias']} "
            f"| {_aciertos(r, 'categoria')} | {_aciertos(r, 'producto')} |")
    con_ia = [f for f in filas if f['ia'] and 'error' not in f['ia']]
    if con_ia:
        lineas += ['', '| Estudiante | Modelo | Coherencia IA | Coherencia experto | Categorías IA | Categorías experto '
                       '| Coinciden con el experto | Descartes R20 |',
                   '|---|---|---|---|---|---|---|---|']
        for f in con_ia:
            lineas.append(f"| {f['usuario']} | {f['ia']['modelo']} | {_v(f['ia']['coherencia'])} "
                          f"| {_v(f['experto']['coherencia'])} | {f['ia']['categorias']} | {f['experto']['categorias']} "
                          f"| {f['ia']['coinciden']} de {f['ia']['n']} | {f['ia']['descartadas_r20']} |")
    return '\n'.join(lineas) + '\n'


def resumen(filas):
    """Promedios para el reporte."""
    def promedio(valores):
        valores = [v for v in valores if v is not None]
        return round(sum(valores) / len(valores)) if valores else None
    con_retencion = [f['retencion'] for f in filas if f['retencion']]
    pruebas = sum(r['pruebas'] for r in con_retencion)
    return {
        'estudiantes': len(filas),
        'coherencia': promedio(f['experto']['coherencia'] for f in filas),
        'explicadas': promedio(f['explicadas'] for f in filas),
        'repetidas': sum(f['experto']['repetidas'] for f in filas),
        'retencion_categoria': _porcentaje(sum(r['categoria'] for r in con_retencion), pruebas),
        'retencion_producto': _porcentaje(sum(r['producto'] for r in con_retencion), pruebas),
        'pruebas_retencion': pruebas,
    }


class Command(BaseCommand):
    help = 'Evalúa las recomendaciones del experto (y opcionalmente de la IA) con métricas de coherencia y retención.'

    def add_arguments(self, parser):
        parser.add_argument('usuarios', nargs='*', type=int)
        parser.add_argument('--simulados', action='store_true', help='Los compradores simulados (@campusgo.test).')
        parser.add_argument('--ia', action='store_true', help='También pedir la sugerencia de la IA (lento).')
        parser.add_argument('--markdown', help='Guardar las tablas en este archivo Markdown.')
        parser.add_argument('--hora', type=int, choices=range(24), metavar='0-23',
                            help='Hora del día de la consulta (R23); por omisión, la hora actual.')

    def handle(self, *args, usuarios=None, simulados=False, ia=False, markdown=None, hora=None, **opciones):
        ahora = None if hora is None else ahora_local().replace(hour=hora, minute=0)
        if simulados:
            usuarios = (usuarios or []) + usuarios_simulados()
        if not usuarios:
            raise CommandError('Indica usuarios (ej. evaluar 28 29) o usa --simulados.')

        filas = []
        for usuario_id in usuarios:
            fila = evaluar_usuario(usuario_id, con_ia=ia, ahora=ahora)
            filas.append(fila)
            self.stdout.write(self.style.MIGRATE_HEADING(f"{fila['usuario']} · {fila['compras']} compras · {fila['diagnostico']}"))
            self.stdout.write(f"  Experto: {', '.join(fila['recomendados'])}")
            if fila['ia']:
                if 'error' in fila['ia']:
                    self.stdout.write(self.style.WARNING(f"  IA: {fila['ia']['error']}"))
                else:
                    self.stdout.write(f"  IA ({fila['ia']['modelo']}): {', '.join(fila['ia']['recomendados'])}")
            if fila['retencion']:
                r = fila['retencion']
                self.stdout.write(f"  Retención: escondí {r['pruebas']} compras, una a la vez → acertó "
                                  f"{r['categoria']} por categoría y {r['producto']} por producto")

        tabla = tabla_markdown(filas)
        r = resumen(filas)
        texto_resumen = (
            f"Promedio con {r['estudiantes']} estudiantes: coherencia {_v(r['coherencia'])}, "
            f"explicadas {_v(r['explicadas'])}, repetidas {r['repetidas']}; retención con "
            f"{r['pruebas_retencion']} compras escondidas: categoría {_v(r['retencion_categoria'])}, "
            f"producto {_v(r['retencion_producto'])}."
        )
        self.stdout.write('\n' + tabla + '\n' + texto_resumen)
        if markdown:
            with open(markdown, 'w', encoding='utf-8') as archivo:
                archivo.write(tabla + '\n' + texto_resumen + '\n')
            self.stdout.write(f'Guardado en {markdown}')

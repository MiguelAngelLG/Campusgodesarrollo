"""Consulta al sistema experto, como una consulta de Prolog.

    python manage.py inferir 13                    # recomendaciones con su porqué
    python manage.py inferir 13 --arbol            # además, el árbol de búsqueda (traza de 4 puertos)
    python manage.py inferir 13 --por-que-no 32    # por qué NO se recomienda el producto 32
    python manage.py inferir --todos               # todos los usuarios con compras

Solo lee la base de datos. Los usuarios se muestran como Usuario_<id>.
"""
from django.core.management.base import BaseCommand, CommandError

from recomendador import hechos
from recomendador.experto import inferir, por_que_no

SIMBOLOS = {'CALL': '→', 'EXIT': '✔', 'FAIL': '✘', 'REDO': '↺', 'REGLA': '⇒'}


class Command(BaseCommand):
    help = 'Consulta recomendable(U, P) al sistema experto y explica el resultado.'

    def add_arguments(self, parser):
        parser.add_argument('usuarios', nargs='*', type=int)
        parser.add_argument('--todos', action='store_true')
        parser.add_argument('--arbol', action='store_true', help='Mostrar el árbol de búsqueda (CALL/EXIT/REDO/FAIL).')
        parser.add_argument('--profundidad', type=int, default=3, help='Profundidad máxima del árbol mostrado.')
        parser.add_argument('--max-lineas', type=int, default=400)
        parser.add_argument('--por-que-no', type=int, metavar='PRODUCTO')
        parser.add_argument('--cantidad', type=int, default=5)

    def handle(self, *args, usuarios=None, todos=False, arbol=False, profundidad=3, max_lineas=400,
               por_que_no=None, cantidad=5, **opciones):
        if todos:
            usuarios = sorted({c.comprador_id for c in hechos.limpiar(hechos.compras_registradas()).compras})
        if not usuarios:
            raise CommandError('Indica uno o más usuarios (ej. inferir 13) o usa --todos.')

        for usuario_id in usuarios:
            self.stdout.write(self.style.MIGRATE_HEADING(f'?- recomendable(usuario_{usuario_id}, P).'))
            if por_que_no is not None:
                self._por_que_no(usuario_id, por_que_no)
                continue
            resultado = inferir(usuario_id, maximo=cantidad, trazar=arbol)
            if arbol:
                self._arbol(resultado.traza, profundidad, max_lineas)
            self._mostrar(resultado)

    def _mostrar(self, resultado):
        self.stdout.write('  Diagnóstico:')
        for regla, texto in resultado.diagnosticos or [('—', 'Sin conclusiones')]:
            self.stdout.write(f'    [{regla}] {texto}')
        self.stdout.write('  Recomendaciones:')
        if not resultado.recomendaciones:
            self.stdout.write('    Ninguna regla produjo recomendaciones.')
        for i, rec in enumerate(resultado.recomendaciones, 1):
            self.stdout.write(
                f'    {i}. P = {rec.producto_id} · {rec.nombre} ({rec.categoria}, ${rec.precio}) · '
                f'puntaje {rec.puntaje:.3f} · P(compra|cat) {rec.probabilidad:.2f} · confianza {rec.confianza}')
            for regla, razon in zip(rec.reglas, rec.razones):
                self.stdout.write(f'         [{regla}] {razon}')
        self.stdout.write('')

    def _por_que_no(self, usuario_id, producto_id):
        self.stdout.write(f'  ¿Por qué no el producto {producto_id}?')
        for regla, texto in por_que_no(usuario_id, producto_id):
            self.stdout.write(f'    [{regla}] {texto}')
        self.stdout.write('')

    def _arbol(self, traza, profundidad, max_lineas):
        self.stdout.write('  Árbol de búsqueda (→ CALL, ✔ EXIT, ↺ REDO, ✘ FAIL, ⇒ regla aplicada):')
        lineas = [e for e in traza if e.profundidad <= profundidad]
        for evento in lineas[:max_lineas]:
            sangria = '  ' * (evento.profundidad + 2)
            etiqueta = f'{evento.regla} · ' if evento.regla else ''
            self.stdout.write(f'{sangria}{SIMBOLOS[evento.puerto]} {etiqueta}{evento.meta}')
        if len(lineas) > max_lineas:
            self.stdout.write(f'    … {len(lineas) - max_lineas} líneas más (usa --max-lineas o --profundidad)')
        self.stdout.write('')

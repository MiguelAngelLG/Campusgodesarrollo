"""Búsqueda A* sobre la red semántica para un estudiante.

    python manage.py astar 21            # las 5 rutas de menor costo a productos recomendables
    python manage.py astar 21 --traza    # además, el orden de expansión (g, h, f, frontera)
    python manage.py astar 21 -k 8

Solo lee la base de datos.
"""
from django.core.management.base import BaseCommand

from recomendador.busqueda import buscar


class Command(BaseCommand):
    help = 'Busca con A* las rutas más cortas del estudiante a productos en la red semántica.'

    def add_arguments(self, parser):
        parser.add_argument('usuarios', nargs='+', type=int)
        parser.add_argument('-k', type=int, default=5, help='Cuántas rutas buscar.')
        parser.add_argument('--traza', action='store_true', help='Mostrar el orden en que A* expande los nodos.')

    def handle(self, *args, usuarios=None, k=5, traza=False, **opciones):
        for usuario_id in usuarios:
            grafo, resultado = buscar(usuario_id, k)
            self.stdout.write(self.style.MIGRATE_HEADING(f'A* desde Usuario_{usuario_id}'))
            if traza:
                self.stdout.write('  Expansiones (orden · nodo · g · h · f = g + h · frontera):')
                for e in resultado.expansiones:
                    marca = '  ← meta' if e.es_meta else ''
                    self.stdout.write(f'    {e.orden:>3}. {grafo.nombre(e.nodo):<32} g={e.g:.3f}  h={e.h:.3f}  '
                                      f'f={e.g + e.h:.3f}  abiertos={e.abiertos}{marca}')
            self.stdout.write('  Rutas de menor costo:')
            for i, ruta in enumerate(resultado.rutas, 1):
                camino = ' → '.join(grafo.nombre(n) for n in ruta.nodos)
                self.stdout.write(f'    {i}. {camino}   (costo {ruta.costo:.3f})')
            self.stdout.write(f'  Nodos expandidos: {len(resultado.expansiones)} de {resultado.total_nodos}\n')

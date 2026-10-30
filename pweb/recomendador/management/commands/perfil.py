"""Muestra el perfil de consumo de uno o varios usuarios.

    python manage.py perfil 21 13     # usuarios concretos
    python manage.py perfil           # todos los que tienen compras limpias

Solo lee la base de datos. Los usuarios se muestran como Usuario_<id>.
"""
from django.core.management.base import BaseCommand

from recomendador import hechos
from recomendador.perfil import perfil_de_consumo


class Command(BaseCommand):
    help = 'Muestra el perfil de consumo (categorías, pesos y regla R2) de los usuarios.'

    def add_arguments(self, parser):
        parser.add_argument('usuarios', nargs='*', type=int)

    def handle(self, *args, usuarios=None, **opciones):
        if not usuarios:
            limpias = hechos.limpiar(hechos.compras_registradas()).compras
            usuarios = sorted({c.comprador_id for c in limpias})

        for usuario_id in usuarios:
            perfil = perfil_de_consumo(usuario_id)
            self.stdout.write(self.style.MIGRATE_HEADING(f'Usuario_{usuario_id}'))
            if perfil.vacio:
                self.stdout.write('  Sin compras limpias.\n')
                continue

            self.stdout.write(
                f'  {perfil.total_compras} compras · ${perfil.gasto_total:,.2f} · '
                f'ticket promedio ${perfil.ticket_promedio:,.2f} · dominante: {perfil.dominante.categoria}'
            )
            for c in perfil.categorias:
                regla = '  ← R2' if c.frecuente else ''
                self.stdout.write(
                    f'  {c.categoria:<11} peso {c.peso:.2f}  {c.compras} compras  '
                    f'{c.unidades} unidades  ${c.gasto:,.2f}{regla}'
                )
            productos = ', '.join(f'{nombre} ×{veces}' for nombre, veces in perfil.productos)
            self.stdout.write(f'  Productos: {productos}\n')

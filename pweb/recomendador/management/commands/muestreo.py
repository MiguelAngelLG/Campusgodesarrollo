"""Genera el muestreo de compras limpio que usa el recomendador.

    python manage.py muestreo                      # solo el resumen
    python manage.py muestreo --salida muestreos/muestreo.json
    python manage.py muestreo --salida muestreos/compras.csv --sin-demo

Solo lee la base de datos. Los usuarios se exportan como Usuario_<id>, sin nombre ni correo.
"""
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand
from django.utils import timezone

from recomendador import hechos


def _fila(compra):
    return {
        'compra_id': compra.id,
        'usuario': f'Usuario_{compra.comprador_id}',
        'producto': compra.nombre,
        'categoria': compra.categoria,
        'cantidad': compra.cantidad,
        'importe': str(compra.importe),
        'fecha': compra.fecha.isoformat(),
    }


class Command(BaseCommand):
    help = 'Resume y exporta el historial de compras limpio (hechos del recomendador).'

    def add_arguments(self, parser):
        parser.add_argument('--salida', help='Archivo .json (todo) o .csv (solo compras limpias).')
        parser.add_argument('--sin-demo', action='store_true',
                            help='Descartar también las compras de cuentas de demostración.')

    def handle(self, *args, salida=None, sin_demo=False, **opciones):
        registradas = hechos.compras_registradas()
        demo = hechos.cuentas_demo()
        limpieza = hechos.limpiar(registradas, demo, excluir_demo=sin_demo)
        candidatos = hechos.productos_candidatos()

        self._resumen(registradas, demo, limpieza, candidatos, sin_demo)

        if salida:
            ruta = Path(salida)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            if ruta.suffix.lower() == '.csv':
                self._exportar_csv(ruta, limpieza)
            else:
                self._exportar_json(ruta, demo, limpieza, candidatos, sin_demo)
            self.stdout.write(self.style.SUCCESS(f'Muestreo guardado en {ruta}'))

    def _resumen(self, registradas, demo, limpieza, candidatos, sin_demo):
        escribir = self.stdout.write
        escribir(f'Compras registradas: {len(registradas)}')
        escribir(f'Cuentas de demostración: {", ".join(f"Usuario_{i}" for i in sorted(demo)) or "ninguna"}'
                 + (' (descartadas)' if sin_demo else ' (incluidas)'))
        escribir('Descartadas:')
        for motivo, compras in limpieza.descartadas.items():
            ids = ', '.join(str(c.id) for c in compras)
            escribir(f'  {hechos.MOTIVOS[motivo]}: {len(compras)}' + (f' (ids {ids})' if ids else ''))

        total = sum((c.importe for c in limpieza.compras), Decimal(0))
        compradores = {c.comprador_id for c in limpieza.compras}
        escribir(f'Compras limpias: {len(limpieza.compras)} · importe ${total:,.2f} · '
                 f'{len(compradores)} compradores')

        por_categoria = defaultdict(lambda: [0, Decimal(0)])
        for compra in limpieza.compras:
            por_categoria[compra.categoria][0] += 1
            por_categoria[compra.categoria][1] += compra.importe
        for categoria, (cantidad, importe) in sorted(por_categoria.items(), key=lambda x: -x[1][1]):
            escribir(f'  {categoria}: {cantidad} compras · ${importe:,.2f}')

        escribir(f'Productos candidatos a recomendar (R3, R4): {len(candidatos)}')

    def _exportar_csv(self, ruta, limpieza):
        with ruta.open('w', newline='', encoding='utf-8') as archivo:
            escritor = csv.DictWriter(archivo, fieldnames=list(_fila(limpieza.compras[0]))
                                      if limpieza.compras else ['compra_id'])
            escritor.writeheader()
            escritor.writerows(_fila(c) for c in limpieza.compras)

    def _exportar_json(self, ruta, demo, limpieza, candidatos, sin_demo):
        datos = {
            'generado': timezone.now().isoformat(),
            'criterios': {
                'ventana_duplicados_segundos': int(hechos.VENTANA_DUPLICADOS.total_seconds()),
                'cuentas_demo_incluidas': not sin_demo,
                'cuentas_demo': [f'Usuario_{i}' for i in sorted(demo)],
            },
            'compras': [_fila(c) for c in limpieza.compras],
            'descartadas': [
                {'compra_id': c.id, 'motivo': motivo}
                for motivo, compras in limpieza.descartadas.items() for c in compras
            ],
            'productos_candidatos': [
                {'producto_id': p.id, 'nombre': p.nombre, 'categoria': p.categoria,
                 'precio': str(p.precio), 'inventario': p.inventario}
                for p in candidatos
            ],
        }
        ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')

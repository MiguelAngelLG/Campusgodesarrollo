"""Pruebas del recomendador con la API de IA (Claude o Gemini, según settings.IA_PROVEEDOR).

    python manage.py probar_ia 21 --simular   # muestra lo que se enviaría; no llama a la API
    python manage.py probar_ia 21             # llama a la API (necesita GEMINI_API_KEY o ANTHROPIC_API_KEY)
    python manage.py probar_ia --todos        # todos los usuarios con compras

Cada llamada real se guarda en muestreos/pruebas-ia/ (está en .gitignore) con la entrada,
las recomendaciones, los tokens y el costo estimado, para documentar los experimentos.
"""
import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from recomendador import hechos, ia
from recomendador.perfil import perfil_de_consumo

CARPETA = Path(settings.BASE_DIR) / 'muestreos' / 'pruebas-ia'


class Command(BaseCommand):
    help = 'Pide recomendaciones a la IA para uno o varios usuarios (o las simula sin gastar).'

    def add_arguments(self, parser):
        parser.add_argument('usuarios', nargs='*', type=int)
        parser.add_argument('--todos', action='store_true', help='Todos los usuarios con compras limpias.')
        parser.add_argument('--simular', action='store_true', help='Solo mostrar la solicitud; no llama a la API.')
        parser.add_argument('--cantidad', type=int, default=ia.MAX_RECOMENDACIONES)

    def handle(self, *args, usuarios=None, todos=False, simular=False, cantidad=None, **opciones):
        if todos:
            usuarios = sorted({c.comprador_id for c in hechos.limpiar(hechos.compras_registradas()).compras})
        if not usuarios:
            raise CommandError('Indica uno o más usuarios (ej. probar_ia 21) o usa --todos.')

        if not simular and not ia.ia_configurada():
            llave = ia.LLAVES.get(ia.proveedor(), 'la llave')
            raise CommandError(f'Falta {llave} en el archivo .env. Usa --simular para probar sin llave.')

        self.stdout.write(f'{ia.descripcion_modelo()}\n')
        costo_total = Decimal(0)
        for usuario_id in usuarios:
            self.stdout.write(self.style.MIGRATE_HEADING(f'Usuario_{usuario_id}'))
            if simular:
                self._simular(usuario_id, cantidad)
                continue
            try:
                resultado = ia.recomendar_con_ia(usuario_id, cantidad)
            except ia.ErrorIA as error:
                self.stdout.write(self.style.ERROR(f'  {error}\n'))
                continue
            self._mostrar(resultado)
            self._guardar(resultado)
            costo_total += resultado.costo_estimado

        if not simular:
            self.stdout.write(f'Costo estimado de esta corrida: ${costo_total:.4f} USD')

    def _simular(self, usuario_id, cantidad):
        candidatos = ia.candidatos_para(usuario_id)
        perfil = perfil_de_consumo(usuario_id)
        solicitud = ia.construir_solicitud(perfil, candidatos, cantidad)
        mensaje = solicitud['messages'][0]['content']
        # Estimación gruesa: ~4 caracteres por token. La cuenta exacta la da la API.
        tokens = (len(solicitud['system']) + len(mensaje) + len(json.dumps(ia.ESQUEMA))) // 4
        entrada, _ = ia.PRECIOS.get(solicitud['model'], (Decimal(0), Decimal(0)))
        self.stdout.write(f'  {len(candidatos)} candidatos · ~{tokens} tokens de entrada '
                          f'(~${tokens * entrada / Decimal(1_000_000):.4f} USD de entrada)')
        self.stdout.write('  Datos que se enviarían (en la API van compactos, en una línea):')
        legible = json.dumps(ia.datos_de_entrada(perfil, candidatos), ensure_ascii=False, indent=1)
        for linea in legible.splitlines():
            self.stdout.write(f'    {linea}')
        self.stdout.write('')

    def _mostrar(self, resultado):
        self.stdout.write(f'  {resultado.resumen_perfil}')
        for i, rec in enumerate(resultado.recomendaciones, 1):
            p = rec.producto
            self.stdout.write(f'  {i}. [{p.id}] {p.nombre} ({p.categoria}, ${p.precio}) · {rec.confianza}')
            self.stdout.write(f'     {rec.razon}')
        if resultado.descartadas:
            self.stdout.write(self.style.WARNING(f'  Descartadas (no eran candidatos válidos): {resultado.descartadas}'))
        self.stdout.write(f'  Tokens: {resultado.tokens_entrada} entrada / {resultado.tokens_salida} salida · '
                          f'~${resultado.costo_estimado:.4f} USD\n')

    def _guardar(self, resultado):
        CARPETA.mkdir(parents=True, exist_ok=True)
        ahora = timezone.now()
        ruta = CARPETA / f'{ahora:%Y%m%d-%H%M%S}-Usuario_{resultado.usuario_id}.json'
        datos = {
            'fecha': ahora.isoformat(),
            'usuario': f'Usuario_{resultado.usuario_id}',
            'proveedor': ia.proveedor(),
            'modelo': resultado.modelo,
            'esfuerzo': settings.IA_ESFUERZO if ia.proveedor() == 'claude' else None,
            'resumen_perfil': resultado.resumen_perfil,
            'recomendaciones': [
                {'producto_id': r.producto.id, 'nombre': r.producto.nombre, 'categoria': r.producto.categoria,
                 'razon': r.razon, 'confianza': r.confianza}
                for r in resultado.recomendaciones
            ],
            'descartadas': resultado.descartadas,
            'tokens_entrada': resultado.tokens_entrada,
            'tokens_salida': resultado.tokens_salida,
            'costo_estimado_usd': str(resultado.costo_estimado),
        }
        ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding='utf-8')
        self.stdout.write(f'  Guardado en {ruta.relative_to(settings.BASE_DIR)}\n')

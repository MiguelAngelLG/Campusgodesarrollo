"""Recomendaciones con una API de IA (etapa 4: pruebas con la API de IA).

Le manda a la IA (Claude o Gemini) el perfil de consumo (fase 2) y los productos candidatos
(fase 1) y recibe recomendaciones en JSON con una razón para cada una. El código valida que
cada producto recomendado exista entre los candidatos: la IA nunca puede inventar productos.

El proveedor sale de settings.IA_PROVEEDOR. Gemini (capa gratuita) se llama por REST, sin
dependencias nuevas, y si un modelo está saturado prueba el siguiente de IA_GEMINI_MODELOS.

Sin llave la IA queda desactivada (IANoConfigurada) y el resto de la página sigue
funcionando. Detalle en docs/recomendador/API-IA.md.
"""
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from decimal import Decimal
from types import SimpleNamespace

from django.conf import settings

from recomendador import hechos
from recomendador.experto import candidatos_aprobados
from recomendador.perfil import perfil_de_consumo

MAX_RECOMENDACIONES = 5

# Precio en dólares por millón de tokens (entrada, salida), para estimar el costo de cada prueba.
PRECIOS = {
    'claude-opus-5-5': (Decimal('4'), Decimal('20')),
    'claude-sonnet-5-5': (Decimal('2'), Decimal('10')),
    'claude-haiku-5-5': (Decimal('0.10'), Decimal('0.50')),
}

# Claude Haiku no tiene respaldo automático en el servidor; los demás modelos sí.
MODELOS_SIN_RESPALDO = ('claude-haiku',)

INSTRUCCIONES = """Eres el sistema recomendador de Campus Go, un marketplace universitario donde \
los estudiantes compran y venden productos entre ellos.

Recibirás el perfil de consumo de un estudiante y la lista de productos que se pueden recomendar. \
Elige los productos que más probablemente le interesen y explica cada elección en una frase corta, \
dirigida al estudiante y en español.

Reglas de la base de conocimiento:
- R1: prioriza productos de su categoría dominante.
- R2: las categorías marcadas como frecuentes ya tienen más peso; respétalo.
- Vetos (R17, R18, R19, R21, R25): todos los candidatos ya los pasaron; tienen existencias, nombres \
válidos, no son del estudiante, no repiten algo que ya compró (salvo comida o servicios) y no están \
ya en su carrito. \
Recomienda solo productos de la lista, usando su producto_id exacto (R20).
- R5: si el historial es corto, combina su categoría dominante con productos populares o \
relacionados, y baja la confianza.

Puedes recomendar productos que ya compró si son de consumo frecuente (comida, servicios), pero \
prefiere productos nuevos para él. Ordena de mayor a menor interés. Si ningún candidato encaja, \
devuelve una lista vacía."""

ESQUEMA = {
    'type': 'object',
    'properties': {
        'recomendaciones': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'producto_id': {'type': 'integer'},
                    'razon': {'type': 'string'},
                    'confianza': {'type': 'string', 'enum': ['alta', 'media', 'baja']},
                },
                'required': ['producto_id', 'razon', 'confianza'],
                'additionalProperties': False,
            },
        },
        'resumen_perfil': {'type': 'string'},
    },
    'required': ['recomendaciones', 'resumen_perfil'],
    'additionalProperties': False,
}


LLAVES = {'claude': 'ANTHROPIC_API_KEY', 'gemini': 'GEMINI_API_KEY'}
URL_GEMINI = 'https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent'
# Errores de Gemini que significan "saturado o sin cuota en este modelo": se prueba el siguiente.
GEMINI_REINTENTABLES = {429, 500, 503, 504}
# finishReason de Gemini → stop_reason con el que trabaja interpretar_respuesta.
GEMINI_FIN = {'STOP': 'end_turn', 'MAX_TOKENS': 'max_tokens', 'SAFETY': 'refusal',
              'PROHIBITED_CONTENT': 'refusal', 'BLOCKLIST': 'refusal', 'SPII': 'refusal'}


class IANoConfigurada(Exception):
    """No hay llave para el proveedor de IA elegido: la IA está desactivada."""


class ErrorIA(Exception):
    """La API respondió con un error o con algo que no se pudo usar."""


@dataclass
class Recomendacion:
    producto: hechos.Producto
    razon: str
    confianza: str


@dataclass
class ResultadoIA:
    usuario_id: int
    modelo: str
    recomendaciones: list = field(default_factory=list)
    resumen_perfil: str = ''
    descartadas: list = field(default_factory=list)  # producto_id que la IA inventó o repitió
    tokens_entrada: int = 0
    tokens_salida: int = 0

    @property
    def costo_estimado(self):
        entrada, salida = PRECIOS.get(self.modelo, (Decimal(0), Decimal(0)))
        return (self.tokens_entrada * entrada + self.tokens_salida * salida) / Decimal(1_000_000)


def proveedor():
    return settings.IA_PROVEEDOR


def ia_configurada():
    return bool(os.environ.get(LLAVES.get(proveedor(), 'ANTHROPIC_API_KEY')))


def descripcion_modelo():
    """Texto para los comandos: qué proveedor y qué modelo(s) se usan."""
    if proveedor() == 'gemini':
        return f"Gemini · modelos: {', '.join(settings.IA_GEMINI_MODELOS)}"
    return f'Claude · modelo: {settings.IA_MODELO} · esfuerzo: {settings.IA_ESFUERZO}'


def esquema_gemini(esquema):
    """El esquema JSON de la respuesta en el formato de Gemini (tipos en mayúsculas, sin
    additionalProperties, que Gemini no acepta)."""
    if isinstance(esquema, dict):
        return {
            clave: (valor.upper() if clave == 'type' else esquema_gemini(valor))
            for clave, valor in esquema.items() if clave != 'additionalProperties'
        }
    if isinstance(esquema, list):
        return [esquema_gemini(v) for v in esquema]
    return esquema


class ClienteGemini:
    """Habla con la API REST de Gemini y regresa una respuesta con la misma forma que la de
    Claude (stop_reason, model, content, usage), para que interpretar_respuesta sirva igual.

    `abrir` es urllib.request.urlopen; en las pruebas se cambia por uno falso.
    """

    def __init__(self, llave, modelos, abrir=None, timeout=60):
        self.llave = llave
        self.modelos = list(modelos)
        self.abrir = abrir or urllib.request.urlopen
        self.timeout = timeout
        self.intentos = []  # (modelo, resultado) de cada intento, para la bitácora de pruebas

    def cuerpo(self, solicitud):
        return {
            'systemInstruction': {'parts': [{'text': solicitud['system']}]},
            'contents': [{'role': 'user', 'parts': [{'text': solicitud['messages'][0]['content']}]}],
            'generationConfig': {
                'responseMimeType': 'application/json',
                'responseSchema': esquema_gemini(solicitud['output_config']['format']['schema']),
                'temperature': 0.3,
            },
        }

    def generar(self, solicitud):
        datos = json.dumps(self.cuerpo(solicitud)).encode('utf-8')
        ultimo_error = None
        for modelo in self.modelos:
            peticion = urllib.request.Request(
                URL_GEMINI.format(modelo=modelo), data=datos, method='POST',
                headers={'x-goog-api-key': self.llave, 'Content-Type': 'application/json'})
            try:
                with self.abrir(peticion, timeout=self.timeout) as r:
                    respuesta = json.load(r)
            except urllib.error.HTTPError as error:
                self.intentos.append((modelo, error.code))
                if error.code in GEMINI_REINTENTABLES:
                    ultimo_error = ErrorIA(f'Gemini {modelo} está saturado o sin cuota ({error.code}).')
                    continue
                if error.code in (401, 403):
                    raise ErrorIA('La llave de Gemini no es válida o no tiene permiso (revisa GEMINI_API_KEY).') from error
                if error.code == 404:
                    ultimo_error = ErrorIA(f'El modelo {modelo} no existe o no está disponible.')
                    continue
                raise ErrorIA(f'Gemini rechazó la solicitud ({error.code}).') from error
            except (urllib.error.URLError, TimeoutError) as error:
                self.intentos.append((modelo, 'sin conexión'))
                ultimo_error = ErrorIA('No hay conexión con la API de Gemini.')
                continue
            self.intentos.append((modelo, 'ok'))
            return self.normalizar(respuesta, modelo)
        raise ultimo_error or ErrorIA('No hay modelos de Gemini configurados.')

    @staticmethod
    def normalizar(respuesta, modelo):
        uso = respuesta.get('usageMetadata', {})
        usage = SimpleNamespace(input_tokens=uso.get('promptTokenCount', 0),
                                output_tokens=uso.get('candidatesTokenCount', 0))
        candidatos = respuesta.get('candidates') or []
        if respuesta.get('promptFeedback', {}).get('blockReason') or not candidatos:
            return SimpleNamespace(stop_reason='refusal', model=modelo, content=[], usage=usage)
        candidato = candidatos[0]
        texto = ''.join(p.get('text', '') for p in candidato.get('content', {}).get('parts', []))
        return SimpleNamespace(
            stop_reason=GEMINI_FIN.get(candidato.get('finishReason', 'STOP'), 'end_turn'),
            model=modelo,
            content=[SimpleNamespace(type='text', text=texto)],
            usage=usage,
        )


def candidatos_para(usuario_id, carrito=frozenset()):
    """R20: la IA solo elige entre los productos que el motor aprobó (sin vetos R17, R18, R19, R21, R25).

    Lo que proponga fuera de esta lista se descarta en interpretar_respuesta: gana la regla.
    """
    return [
        hechos.Producto(p['id'], p['vendedor_id'], p['nombre'], p['categoria'], p['precio'], p['inventario'])
        for p in candidatos_aprobados(usuario_id, carrito)
    ]


def datos_de_entrada(perfil, candidatos):
    """Lo que ve la IA: el perfil y los candidatos, sin nombres ni correos de usuarios."""
    return {
        'perfil': {
            'total_compras': perfil.total_compras,
            'gasto_total': str(perfil.gasto_total),
            'categoria_dominante': perfil.dominante.categoria if perfil.dominante else None,
            'categorias': [
                {'categoria': c.categoria, 'peso': round(c.peso, 2), 'compras': c.compras,
                 'frecuente': c.frecuente}
                for c in perfil.categorias
            ],
            'productos_comprados': [nombre for nombre, _ in perfil.productos],
        },
        'candidatos': [
            {'producto_id': p.id, 'nombre': p.nombre, 'categoria': p.categoria, 'precio': str(p.precio)}
            for p in candidatos
        ],
    }


def construir_solicitud(perfil, candidatos, cantidad=MAX_RECOMENDACIONES):
    """Arma los parámetros de la llamada a la API (sin enviarla)."""
    modelo = settings.IA_MODELO
    # JSON compacto: mismos datos con menos tokens (más barato).
    entrada = json.dumps(datos_de_entrada(perfil, candidatos), ensure_ascii=False, separators=(',', ':'))
    solicitud = {
        'model': modelo,
        'max_tokens': 16000,
        'system': INSTRUCCIONES,
        'messages': [{
            'role': 'user',
            'content': f'Recomienda hasta {cantidad} productos para este estudiante.\n\n{entrada}',
        }],
        'output_config': {
            'effort': settings.IA_ESFUERZO,
            'format': {'type': 'json_schema', 'schema': ESQUEMA},
        },
    }
    if not modelo.startswith(MODELOS_SIN_RESPALDO):
        # Si el modelo rechaza la solicitud, el servidor la reintenta con otro modelo.
        solicitud['betas'] = ['server-side-fallback-2026-07-01']
        solicitud['fallbacks'] = 'default'
    return solicitud


def _crear_cliente():
    if proveedor() == 'gemini':
        return ClienteGemini(os.environ['GEMINI_API_KEY'], settings.IA_GEMINI_MODELOS)
    import anthropic
    return anthropic.Anthropic(max_retries=2, timeout=120.0)


def _enviar(cliente, solicitud):
    if isinstance(cliente, ClienteGemini):
        return cliente.generar(solicitud)
    import anthropic
    try:
        if 'betas' in solicitud:
            return cliente.beta.messages.create(**solicitud)
        return cliente.messages.create(**solicitud)
    except anthropic.AuthenticationError as error:
        raise ErrorIA('La llave de la API no es válida (revisa ANTHROPIC_API_KEY).') from error
    except anthropic.PermissionDeniedError as error:
        raise ErrorIA('La llave no tiene permiso para usar este modelo o se acabaron los créditos.') from error
    except anthropic.NotFoundError as error:
        raise ErrorIA(f'El modelo {solicitud["model"]} no existe o no está disponible.') from error
    except anthropic.RateLimitError as error:
        raise ErrorIA('Demasiadas solicitudes seguidas; espera un momento e inténtalo otra vez.') from error
    except anthropic.BadRequestError as error:
        raise ErrorIA(f'La API rechazó la solicitud: {error.message}') from error
    except anthropic.APIStatusError as error:
        raise ErrorIA(f'Error del servidor de la API ({error.status_code}).') from error
    except anthropic.APIConnectionError as error:
        raise ErrorIA('No hay conexión con la API de Claude.') from error


def interpretar_respuesta(respuesta, usuario_id, candidatos, cantidad=MAX_RECOMENDACIONES):
    """Convierte la respuesta de la API en un ResultadoIA, validando los productos."""
    if respuesta.stop_reason == 'refusal':
        raise ErrorIA('El modelo se negó a responder esta solicitud.')
    if respuesta.stop_reason == 'max_tokens':
        raise ErrorIA('La respuesta se cortó por longitud.')

    texto = next((b.text for b in respuesta.content if b.type == 'text'), None)
    try:
        datos = json.loads(texto)
    except (TypeError, ValueError) as error:
        raise ErrorIA('La respuesta no es un JSON válido.') from error

    resultado = ResultadoIA(
        usuario_id=usuario_id,
        modelo=respuesta.model,
        resumen_perfil=datos.get('resumen_perfil', ''),
        tokens_entrada=respuesta.usage.input_tokens,
        tokens_salida=respuesta.usage.output_tokens,
    )
    por_id = {p.id: p for p in candidatos}
    usados = set()
    for item in datos.get('recomendaciones', []):
        producto = por_id.get(item.get('producto_id'))
        if producto is None or producto.id in usados or len(resultado.recomendaciones) >= cantidad:
            resultado.descartadas.append(item.get('producto_id'))
            continue
        usados.add(producto.id)
        resultado.recomendaciones.append(Recomendacion(producto, item.get('razon', ''), item.get('confianza', 'baja')))
    return resultado


def recomendar_con_ia(usuario_id, cantidad=MAX_RECOMENDACIONES, cliente=None, carrito=frozenset()):
    """Pide recomendaciones a la IA para un usuario. Lanza IANoConfigurada o ErrorIA."""
    if cliente is None:
        if not ia_configurada():
            raise IANoConfigurada(f'Falta {LLAVES.get(proveedor(), "la llave")} en el archivo .env.')
        cliente = _crear_cliente()

    candidatos = candidatos_para(usuario_id, carrito)
    if not candidatos:
        return ResultadoIA(usuario_id=usuario_id, modelo=settings.IA_MODELO)

    solicitud = construir_solicitud(perfil_de_consumo(usuario_id), candidatos, cantidad)
    respuesta = _enviar(cliente, solicitud)
    return interpretar_respuesta(respuesta, usuario_id, candidatos, cantidad)

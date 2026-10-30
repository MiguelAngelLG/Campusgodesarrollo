"""Perfil de consumo (etapa 5): qué categorías compra un usuario, con qué frecuencia y cuánto gasta.

Se calcula a partir del historial limpio de hechos.py. El peso de cada categoría es la
proporción de compras que hizo en ella; la regla R2 aumenta el peso de las categorías
frecuentes. Detalle en docs/recomendador/PERFIL-DE-CONSUMO.md.
"""
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal

from recomendador import hechos

# R2: SI el usuario compró en una categoría al menos UMBRAL_FRECUENTE veces
# ENTONCES el peso de esa categoría se multiplica por FACTOR_R2.
UMBRAL_FRECUENTE = 3
FACTOR_R2 = 1.5

NOMBRES_CATEGORIA = {
    'tecnologia': '💻 Tecnología',
    'libros': '📚 Libros',
    'comida': '🍕 Comida',
    'ropa': '👕 Ropa',
    'servicios': '🔧 Servicios',
    'otros': '✨ Otros',
}


@dataclass
class CategoriaPerfil:
    categoria: str
    compras: int
    unidades: int
    gasto: Decimal
    peso: float = 0.0
    frecuente: bool = False  # se le aplicó R2

    @property
    def nombre(self):
        return NOMBRES_CATEGORIA.get(self.categoria, self.categoria)

    @property
    def porcentaje(self):
        return round(self.peso * 100)


@dataclass
class PerfilConsumo:
    usuario_id: int
    categorias: list = field(default_factory=list)  # ordenadas de mayor a menor peso
    productos: list = field(default_factory=list)   # (nombre, veces) más comprados
    total_compras: int = 0
    gasto_total: Decimal = Decimal(0)
    ultima_compra: object = None

    @property
    def vacio(self):
        return self.total_compras == 0

    @property
    def dominante(self):
        return self.categorias[0] if self.categorias else None

    @property
    def ticket_promedio(self):
        return self.gasto_total / self.total_compras if self.total_compras else Decimal(0)


def construir_perfil(usuario_id, compras):
    """Arma el perfil a partir de una lista de compras ya limpias."""
    perfil = PerfilConsumo(usuario_id)
    if not compras:
        return perfil

    por_categoria = {}
    for compra in compras:
        datos = por_categoria.setdefault(
            compra.categoria, CategoriaPerfil(compra.categoria, 0, 0, Decimal(0)))
        datos.compras += 1
        datos.unidades += compra.cantidad
        datos.gasto += compra.importe

    # Peso base: proporción de compras (no de unidades ni de dinero, para que una compra
    # de 8 cargadores o un producto caro no dominen el perfil). Después se aplica R2.
    for datos in por_categoria.values():
        datos.frecuente = datos.compras >= UMBRAL_FRECUENTE
        datos.peso = datos.compras * (FACTOR_R2 if datos.frecuente else 1)

    suma = sum(d.peso for d in por_categoria.values())
    for datos in por_categoria.values():
        datos.peso /= suma

    perfil.categorias = sorted(por_categoria.values(), key=lambda d: (-d.peso, -d.gasto, d.categoria))
    perfil.productos = Counter(c.nombre for c in compras).most_common(5)
    perfil.total_compras = len(compras)
    perfil.gasto_total = sum((c.importe for c in compras), Decimal(0))
    perfil.ultima_compra = max(c.fecha for c in compras)
    return perfil


def perfil_de_consumo(usuario_id):
    return construir_perfil(usuario_id, hechos.historial(usuario_id))

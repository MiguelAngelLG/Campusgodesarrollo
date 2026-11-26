"""Base de conocimiento del sistema experto: reglas R01–R25 escritas como cláusulas.

Cada regla se lee como en Prolog. Por ejemplo, R10:

    impulsa(U, P, 'R10', C) :- dominante(U, C), categoria(P, C).

"Se impulsa el producto P para el estudiante U si su categoría dominante es C y P es de C."

Los datos de cada regla (prioridad, tipo, origen, explicación) están en reglas.csv, que es la
misma tabla de docs/modelado/REGLAS.md. Las reglas no saben de dónde vienen los hechos: eso lo
hace memoria.py. Ver docs/recomendador/MOTOR.md.

Dónde vive cada regla:
- R01, R02 (limpieza) y R04, R11 (perfil) se aplican al cargar la memoria de trabajo
  (hechos.py y perfil.py); aquí llegan como hechos ya concluidos.
- R03, R05–R10, R12–R15, R17–R19 y R21–R25 son cláusulas de este archivo.
- R16 (Bayes), la parte de ranking de R09 y el cupo por categoría de R22 están en experto.py;
  R20 en ia.py.
"""
import csv
from dataclasses import dataclass
from pathlib import Path

from recomendador.motor import variables

ARCHIVO_REGLAS = Path(__file__).with_name('reglas.csv')

CATEGORIAS = ['tecnologia', 'libros', 'comida', 'ropa', 'servicios', 'otros']
CONSUMO_CICLICO = ['comida', 'servicios']  # R08: categorías que se recompran (lluvia de ideas, Campus 2)

U, P, Q, C, N, T, X, R, D, F = variables('U P Q C N T X R D F')


@dataclass(frozen=True)
class Regla:
    id: str
    prioridad: str
    tipo: str
    cuando: str
    entonces: str
    origen: str
    explicacion: str

    @property
    def nivel(self):
        """P5 → 5 … P1 → 1 (a mayor nivel, antes se evalúa)."""
        return int(self.prioridad[1:])

    def explicar(self, dato=''):
        return self.explicacion.format(dato=dato)


def cargar_tabla():
    with ARCHIVO_REGLAS.open(encoding='utf-8') as archivo:
        return {fila['id']: Regla(**fila) for fila in csv.DictReader(archivo)}


REGLAS = cargar_tabla()


def cargar_conocimiento(motor):
    """Agrega al motor los hechos fijos del dominio y todas las reglas."""
    for categoria in CATEGORIAS:
        motor.hecho('categoria_del_campus', categoria)
    for categoria in CONSUMO_CICLICO:
        motor.hecho('consumo_ciclico', categoria)

    # Definiciones auxiliares sobre la memoria de trabajo: compra(U, Id, Categoria, Producto)
    motor.regla(('compro_en', U, C), ('compra', U, '_', C, '_'))
    motor.regla(('compro_producto', U, P), ('compra', U, '_', '_', P))
    motor.regla(('disponible', P),
                ('inventario', P, N), ('>', N, 0), ('estado', P, 'disponible'), ('activo', P, 1))

    # ---------- Diagnóstico: de la evidencia a una conclusión sobre el estudiante ----------
    motor.regla(('frecuente', U, C),
                ('categoria_del_campus', C), ('contar', N, ('compro_en', U, C)), ('>=', N, 3),
                regla='R03')
    motor.regla(('arranque_en_frio', U),
                ('contar', N, ('compro_en', U, '_')), ('=:=', N, 0),
                regla='R05')
    motor.regla(('historial_corto', U),
                ('contar', N, ('compro_en', U, '_')), ('>=', N, 1), ('=<', N, 2),
                regla='R06')
    motor.regla(('interes_explicito', U, P),
                ('favorito', U, P), ('no', ('compro_producto', U, P)), ('no', ('nombre_prueba', P)),
                regla='R07')
    motor.regla(('recurrente', U, P),
                ('compro_producto', U, P), ('categoria', P, C), ('consumo_ciclico', C),
                ('contar', N, ('compro_producto', U, P)), ('>=', N, 2),
                regla='R08')
    motor.regla(('fuera_de_rango', U, P),
                ('ticket_promedio', U, T), ('precio', P, X), ('>', X, ('*', 2, T)),
                regla='R09')
    # R23 (diagnóstico de horario): compró el mismo producto de consumo 2+ veces en la misma franja.
    motor.regla(('habito_horario', U, P, F),
                ('compra_franja', U, '_', P, F), ('categoria', P, C), ('consumo_ciclico', C),
                ('contar', N, ('compra_franja', U, '_', P, F)), ('>=', N, 2),
                regla='R23')

    # ---------- Causales: de una condición a una acción (impulsar un producto) ----------
    # impulsa(U, P, Regla, Dato): Dato es lo que va en la explicación ({dato} en reglas.csv).
    motor.regla(('impulsa', U, P, 'R10', C),
                ('dominante', U, C), ('categoria', P, C),
                regla='R10')
    motor.regla(('impulsa', U, P, 'R12', P),
                ('interes_explicito', U, P),
                regla='R12')
    motor.regla(('impulsa', U, Q, 'R13', P),
                ('compro_producto', U, P), ('comprados_juntos', P, Q), ('\\=', Q, P),
                regla='R13')
    motor.regla(('impulsa', U, P, 'R14', P),
                ('recurrente', U, P),
                regla='R14')
    motor.regla(('impulsa', U, P, 'R15', ''),
                ('arranque_en_frio', U), ('popular', P),
                regla='R15')
    # R24 (carrito, hecho volátil): lo que se suele comprar junto con algo que ya tiene en el carrito.
    motor.regla(('impulsa', U, Q, 'R24', P),
                ('en_carrito', U, P), ('comprados_juntos', P, Q), ('\\=', Q, P),
                regla='R24')
    # R23 (horario, usa el hecho volátil franja_actual): si es la hora en que suele comprarlo.
    motor.regla(('impulsa', U, P, 'R23', F),
                ('franja_actual', F), ('habito_horario', U, P, F),
                regla='R23')
    # R22 (diversidad): sus otras categorías también cuentan, no solo la dominante. El cupo por
    # categoría en el orden final está en experto.py.
    motor.regla(('impulsa', U, P, 'R22', C),
                ('dominante', U, D), ('categoria_del_campus', C), ('\\=', C, D), ('compro_en', U, C),
                ('categoria', P, C),
                regla='R22')

    # ---------- Vetos (P5): anulan cualquier impulso ----------
    motor.regla(('vetado', U, P, 'R17'), ('no', ('disponible', P)), regla='R17')
    motor.regla(('vetado', U, P, 'R18'), ('nombre_prueba', P), regla='R18')
    motor.regla(('vetado', U, P, 'R19'), ('vendedor', P, U), regla='R19')
    # R21: lo que ya compró no se vuelve a ofrecer, salvo lo de consumo (comida y servicios),
    # que se recompra y lo impulsa R14.
    motor.regla(('vetado', U, P, 'R21'),
                ('compro_producto', U, P), ('categoria', P, C), ('no', ('consumo_ciclico', C)),
                regla='R21')
    # R25: lo que ya está en su carrito no se le recomienda (hecho volátil).
    motor.regla(('vetado', U, P, 'R25'), ('en_carrito', U, P), regla='R25')

    # ---------- Meta principal ----------
    # recomendable(U, P, R, D) :- impulsa(U, P, R, D), \+ vetado(U, P, _).
    motor.regla(('recomendable', U, P, R, D),
                ('impulsa', U, P, R, D), ('no', ('vetado', U, P, '_')))

# Evaluación del recomendador (etapa 8 · objetivo 7 del anteproyecto)

> *"Realizar pruebas con diferentes historiales de compra para evaluar la utilidad y coherencia
> de las recomendaciones generadas."* — Anteproyecto, objetivo particular 7.

Fecha: **26-nov-2026** · Datos: los 5 compradores simulados de la [bitácora §19](../materia-ia/BITACORA.md)
(base local, sin compradores reales) · Comando: `python manage.py evaluar --simulados [--ia]`
(código en `pweb/recomendador/management/commands/evaluar.py`).

## Qué se mide

| Métrica | Qué significa | Cómo se calcula |
|---|---|---|
| **Coherencia** | ¿Lo recomendado tiene que ver con el estudiante? | % de las 5 recomendaciones en categorías donde ya compró; en arranque en frío, % que viene de lo más comprado del campus (R15) |
| **Dominante** | ¿Respeta su interés principal? | % en su categoría dominante (R04) |
| **Repetidas** | ¿Le ofrece lo que ya tiene? | productos ya comprados que no son de consumo (deben ser 0 por R21) |
| **Explicadas** | ¿Cada recomendación dice por qué? | % con al menos una razón (módulo de explicación) |
| **Categorías** | Variedad | número de categorías distintas entre las 5 |
| **Retención** (*leave-one-out*) | ¿Habría predicho lo que el estudiante compró? | se esconde cada compra, una a la vez, se vuelve a inferir y se revisa si su **categoría** o el **producto** escondido aparecen entre las 5 recomendaciones |

La retención es la prueba más exigente: el sistema no ve la compra que tiene que adivinar.

## Resultados del sistema experto

| Estudiante | Perfil | Compras | Diagnóstico | Coherencia | Dominante | Repetidas | Explicadas | Categorías | Retención: categoría | Retención: producto |
|---|---|---|---|---|---|---|---|---|---|---|
| Usuario_28 | Sistemas (tecnología) | 8 | R04, R03, R07 | 100% | 100% | 0 | 100% | 1 | 6 de 8 | 2 de 8 |
| Usuario_29 | Cafetería (comida, recompra) | 9 | R04, R03, R07, R08 | 100% | 100% | 0 | 100% | 1 | 8 de 9 | 5 de 9 |
| Usuario_30 | Variado | 10 | R04, R03, R07 | 100% | 100% | 0 | 100% | 1 | 3 de 10 | 0 de 10 |
| Usuario_31 | Primer semestre (historial corto) | 2 | R06, R04 | 100% | 100% | 0 | 100% | 1 | 0 de 2 | 0 de 2 |
| Usuario_32 | Nuevo ingreso (sin compras) | 0 | R05 | 100% | — | 0 | 100% | 2 | — | — |

**Promedio:** coherencia **100%**, explicadas **100%**, repetidas **0**. Retención sobre
29 compras escondidas: **59% por categoría** y **24% por producto**.

## Experto contra IA (Gemini, gobernada por R20)

Misma evaluación con la sugerencia de la IA (`--ia`). La IA solo puede elegir entre los
candidatos que aprobó el experto.

| Estudiante | Modelo | Coherencia IA | Coherencia experto | Categorías IA | Categorías experto | Coinciden con el experto | Descartes R20 |
|---|---|---|---|---|---|---|---|
| Usuario_28 | gemini-3.5-flash-lite | 100% | 100% | 3 | 1 | 2 de 5 | 0 |
| Usuario_29 | gemini-3.5-flash-lite | 100% | 100% | 2 | 1 | 1 de 5 | 0 |
| Usuario_30 | gemini-3.5-flash-lite | 100% | 100% | 3 | 1 | 0 de 5 | 0 |
| Usuario_31 | gemini-3.5-flash-lite | 100% | 100% | 2 | 1 | 1 de 4 | 0 |
| Usuario_32 | gemini-3.5-flash-lite | 60% | 100% | 4 | 2 | 3 de 5 | 0 |

La IA no es determinista: otra corrida puede elegir otros productos. Estos números son de una
corrida; el comando guarda cada una para repetir la comparación.

## Conclusiones

1. **El experto es coherente y explicable.** El 100% de sus recomendaciones está en categorías
   del estudiante, todas traen su "¿por qué?" y ninguna repite algo que ya tiene (R21).
2. **Acierta bien la categoría cuando el perfil es claro.** Con un solo interés fuerte
   (Sistemas, Cafetería) la retención por categoría es de 75–89%. En comida acierta incluso el
   producto (5 de 9), gracias a la recompra (R08/R14) y a lo que se compra junto (R13).
3. **Debilidad: poca variedad.** El experto recomienda casi solo la categoría dominante (R10),
   así que falla con perfiles variados (Variado: 3 de 10) y con historial corto (0 de 2). Es la
   consecuencia esperada de un sistema basado en reglas sin componente colaborativo.
4. **La IA complementa esa debilidad.** Con los mismos candidatos aprobados, Gemini mezcla de 2 a
   4 categorías (tecnología + libros + servicios para el de Sistemas) sin perder coherencia en
   los perfiles con historial. En arranque en frío baja a 60% porque no se limita a lo popular.
5. **La gobernanza funciona.** En las 5 consultas R20 no tuvo que descartar nada: la IA respetó
   los vetos porque nunca recibe productos vetados.

**Mejora propuesta (siguiente iteración):** una regla de **diversidad** que, cuando hay una
segunda categoría frecuente (R03) o el historial es corto, reserve uno o dos lugares para otra
categoría. Se espera que suba la retención del perfil Variado sin bajar la coherencia.

## Segunda iteración: regla de diversidad R22 (26-nov)

Se implementó la mejora como **R22** (ver [REGLAS.md](../modelado/REGLAS.md)): impulsa productos
de las otras categorías donde el estudiante compra y, al ordenar, ninguna categoría ocupa más de
3 de 5 lugares si hay candidatos de otras. Misma evaluación, mismos datos:

| Estudiante | Categorías antes → después | Dominante antes → después | Retención categoría antes → después | Retención producto antes → después |
|---|---|---|---|---|
| Usuario_28 · Sistemas | 1 → 2 | 100% → 60% | 6 → 6 de 8 | 2 → 0 de 8 |
| Usuario_29 · Cafetería | 1 → 2 | 100% → 60% | 8 → 8 de 9 | 5 → 5 de 9 |
| Usuario_30 · Variado | 1 → 2 | 100% → 60% | **3 → 7 de 10** | 0 → 0 de 10 |
| Usuario_31 · Primer semestre | 1 → 2 | 100% → 60% | 0 → 0 de 2 | 0 → 0 de 2 |
| Usuario_32 · Nuevo ingreso | 2 → 2 | — | — | — |

| Promedio | Sin R22 | Con R22 |
|---|---|---|
| Coherencia | 100% | **100%** |
| Repetidas | 0 | **0** |
| Categorías por estudiante | 1.2 | **2** |
| Retención por categoría | 59% | **72%** |
| Retención por producto | 24% | 17% |

**Lectura:** R22 cumple su objetivo: más variedad y **+13 puntos** de acierto por categoría sin
perder coherencia. El costo es menos acierto exacto de producto, porque la categoría dominante
tiene menos lugares (el Estudiante de Sistemas pierde los 2 aciertos de tecnología). Es el
equilibrio clásico entre **precisión y diversidad**. El perfil de primer semestre sigue en 0
porque, al esconder una de sus 2 compras, le queda una sola categoría: con historial tan corto
no hay de dónde diversificar (por eso R06 marca confianza baja).

## Tercera iteración: horarios R23 (26-nov)

R23 recomienda lo que el estudiante suele comprar **a la hora de la consulta**. Con `--hora` se
fija la hora para que la evaluación sea repetible:

| Hora | Coherencia | Retención categoría | Retención producto | Primer lugar de la Cafetería |
|---|---|---|---|---|
| 08:00 (mañana) | 100% | 72% | 17% | **Café americano** (R13, R14, **R23**, R10) |
| 13:00 (mediodía) | 100% | 72% | 17% | **Burrito de asada** (R13, R14, **R23**, R10) |
| 17:00 (tarde) | 100% | 72% | 17% | Café americano (R13, R14, R10) |

**Lectura:** R23 no cambia los promedios: no agrega productos nuevos (el café y el burrito ya
entraban por la recompra, R14), **cambia el orden según la hora**. Su aporte es de contexto: lo
primero que ve el estudiante es lo que suele comprar a esa hora, con su explicación. Para medir
ese efecto haría falta registrar a qué hora compra cada recomendación, que queda como trabajo
futuro.

## Cómo repetirla

```bash
cd pweb
python manage.py evaluar --simulados                       # solo el experto (segundos)
python manage.py evaluar --simulados --hora 8              # fija la hora de la consulta (R23)
python manage.py evaluar --simulados --ia                  # también la IA (≈1 min por estudiante)
python manage.py evaluar --simulados --markdown ../docs/recomendador/evaluacion-nueva.md
```

La evaluación no escribe en la base: esconder una compra solo afecta a la memoria de trabajo de
esa consulta (`cargar_memoria(..., ocultar=...)`).

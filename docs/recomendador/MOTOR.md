# Fase 5 — Motor de inferencia V01 (sistema experto)

Etapa 6 de la metodología y "V01 del desarrollo" del Avance 2. El sistema experto ya razona:
recibe los hechos de un estudiante, aplica las reglas R01–R20 con **backtracking** y entrega
recomendaciones con su **porqué**. También responde **por qué no** se recomienda un producto.

Código: `pweb/recomendador/` (`motor.py`, `base_conocimiento.py`, `memoria.py`, `experto.py`) ·
Comando: `manage.py inferir` · Pruebas: `pweb/recomendador/tests_motor.py`

## Por qué en Python y no en Prolog

El curso enseña los sistemas expertos con Prolog, pero Prolog es el **modelo conceptual**, no un
requisito de herramienta. El motor está escrito en Python, dentro de Django, y **conserva la forma
de Prolog**:

| Prolog | Motor de Campus Go |
|---|---|
| Hecho `categoria(15, tecnologia).` | `motor.hecho('categoria', 15, 'tecnologia')` |
| Regla `impulsa(U,P,r10,C) :- dominante(U,C), categoria(P,C).` | `motor.regla(('impulsa', U, P, 'R10', C), ('dominante', U, C), ('categoria', P, C))` |
| Variables en mayúscula, `_` anónima | `Var('P')`; `'_'` es anónima |
| Unificación y backtracking | Las mismas: hechos en orden, metas de izquierda a derecha y retroceso al fallar |
| `\+ Meta` (negación por falla) | `('no', Meta)` |
| `X \= Y`, `>`, `>=`, `=<`, `is` | `('\\=', X, Y)`, `('>', …)`, aritmética `('*', 2, T)` |
| `findall` + `length` | `('contar', N, Meta)` |
| Trazador de 4 puertos (CALL, EXIT, REDO, FAIL) | `consultar(..., trazar=True)` y `inferir --arbol` |

Para comprobar que se comporta como Prolog, la primera prueba automática carga el ejemplo de la
**familia Simpson** del curso. Da las mismas 4 respuestas para `hermano(bart, Y)` (lisa y maggie,
dos veces) y la misma única respuesta para `abuelo(X, bart)`.

## Arquitectura (4 capas)

```
01 HECHOS      memoria.py           BD → hechos: catálogo, compras limpias (R01, R02), perfil (R04, R11),
                                    favoritos, comprados juntos, populares
02 EXPERTO     base_conocimiento.py reglas R03, R05–R10, R12–R15, R17–R19, R21 como cláusulas
               motor.py             unificación + backtracking + traza
03 RANKING     experto.py           R16: P(compra | categoría) con Laplace; R09 baja el puntaje
04 INTERFAZ    manage.py inferir    (la página llega en la fase 6)
```

- La **base de conocimiento está separada del motor**. El motor no sabe nada de Campus Go.
- La prioridad, el tipo y la explicación de cada regla salen de `pweb/recomendador/reglas.csv`,
  la misma tabla que [docs/modelado/REGLAS.md](../modelado/REGLAS.md).
- **Meta principal:**
  `recomendable(U, P, R, D) :- impulsa(U, P, R, D), \+ vetado(U, P, _).`
  Un producto se recomienda si alguna regla causal lo impulsa y ningún veto lo bloquea.
- Si un producto llega por varias reglas, se junta en **una sola tarjeta** con todas sus razones
  (como `setof/3`). Cada regla extra suma evidencia al puntaje:
  `puntaje = P(compra | C) × (1 + 0.5 × (reglas − 1))`, ×0.5 si R09, más la popularidad como desempate.

## Uso

```bash
cd pweb
python manage.py inferir 13                  # recomendaciones con su porqué
python manage.py inferir 13 --arbol          # además, el árbol de búsqueda (CALL/EXIT/REDO/FAIL)
python manage.py inferir 13 --por-que-no 32  # por qué NO se recomienda el producto 32
python manage.py inferir --todos             # todos los usuarios con compras
```

Las opciones `--profundidad` y `--max-lineas` controlan qué tanto del árbol se imprime.

> **26-nov-2026:** hay 5 casos más con compradores simulados (tecnología, comida con recompra,
> variado, historial corto y arranque en frío), evaluados con métricas de coherencia y una
> prueba de retención, y comparados con la IA, en [EVALUACION.md](EVALUACION.md).

## Tres casos de inferencia (datos reales del 29-oct-2026)

### Caso 1 · Usuario_13: historial corto, una sola categoría

**Hechos:** 2 compras de tecnología (cargadores y una laptop).

**Diagnóstico:**
- R06: historial corto.
- R04: tecnología es su categoría dominante.
- R07: tiene "Libro De Contabilidad" en favoritos.

**Inferencia:** R10 recorre los 11 productos de tecnología. 7 caen por vetos: R17 en 11, 13, 28,
29, 33 y 40, y R18 en 32, 44 y 45. Pasan 14 y 15. El favorito no se recomienda: está inactivo (R17).

| # | Producto | Reglas | P(compra \| cat) | Confianza |
|---|---|---|---|---|
| 1 | Cables Ethernet | R10 | 0.38 | baja (R06) |
| 2 | RTX 6090 | R10 | 0.38 | baja (R06) |

El árbol completo está en [docs/modelado/AUTOMATA.md §2.1](../modelado/AUTOMATA.md).

### Caso 2 · Usuario_21: perfil variado, varias reglas a la vez

**Hechos:** 11 compras en 6 categorías, 4 favoritos y pedidos de varios productos.

**Diagnóstico:**
- R04: servicios es su categoría dominante.
- R03: es frecuente en servicios y en tecnología.
- R07: tiene interés explícito en "pizza".
- R08: compra "Bocchichona" de forma recurrente.

| # | Producto | Reglas que disparan | Por qué |
|---|---|---|---|
| 1 | Bocchichona | R13 + R14 + R10, con R09 | Se suele comprar junto con charizard · lo compras seguido · la mayoría de tus compras son de servicios · *es más caro de lo que sueles gastar* |
| 2 | lulu | R10 | Servicios es tu categoría principal |
| 3 | Curso de Inglés Intensivo | R10 | Servicios es tu categoría principal |
| 4 | Hamburguesas | R13 | Se suele comprar junto con Libro de Contabilidad |
| 5 | pizza | R12 | La guardaste en favoritos y sigue disponible |

Bocchichona acumula tres reglas, pero **R09 le baja el puntaje** a la mitad: cuesta más del doble
de lo que el estudiante gasta en promedio. R09 no veta, solo pondera. Por eso queda casi empatado
con productos que tienen una sola regla. El favorito "21332" **no** se considera: su nombre es de
prueba.

### Caso 3 · Usuario_9: sin compras (arranque en frío, razonamiento no monótono)

**Hechos:** ninguna compra.

**Diagnóstico:** R05, arranque en frío.

**Inferencia:** R15 recomienda los más comprados del campus: Cables Ethernet, Bocchichona y lulu.
Con P(compra | cat) = 1/6 para todas las categorías (no hay evidencia), la popularidad decide el orden.

Cuando este estudiante haga su primera compra, R05 deja de cumplirse, **R15 se retracta** y entran
R04/R10. Agregar un hecho elimina conclusiones anteriores: eso es razonamiento no monótono. Hay
una prueba automática que lo verifica.

### "¿Por qué no?" (módulo de explicación, estilo MYCIN)

```
inferir 13 --por-que-no 32  →  [R18] Su nombre parece de una publicación de prueba
inferir 13 --por-que-no 28  →  [R17] Ya no tiene existencias o no está disponible
inferir 23 --por-que-no 42  →  [R19] Es una publicación tuya
inferir 13 --por-que-no 21  →  Ninguna regla lo impulsa: no coincide con tu categoría principal…
```

## En la página (fase 6)

El sistema experto ya es la **interfaz** que pide el profesor: entran los hechos del estudiante y
salen conclusiones con su explicación.

| Dónde | Qué muestra |
|---|---|
| **Catálogo** (arriba) | "✨ Recomendado para ti": hasta 4 tarjetas con la razón principal y un **"¿Por qué?"** desplegable con cada regla (ID + frase) y la confianza |
| **Para ti** (menú lateral, `/para-ti/`) | "Lo que sabemos de ti" (diagnósticos R03–R08) · hasta 8 recomendaciones · formulario **"¿Por qué no me recomiendan…?"** para cualquier producto · "Cómo se decide" en 5 pasos · botón **"Ver el árbol de búsqueda"** con la traza coloreada (útil para la demo del Avance) |

- **La página nunca se cae por el experto.** Si el motor falla, el catálogo se muestra sin la
  sección y el error queda en el registro (`logging`).
- **R20, gobernanza de la IA:** `ia.candidatos_para()` ahora pide al motor los productos sin
  vetos (`experto.candidatos_aprobados`). La IA solo puede elegir entre ellos, y lo que proponga
  fuera de la lista se descarta: **gana la regla**.

Código: `pweb/recomendador/views.py`, `pweb/templates/recomendador/para_ti.html`, tarjeta
`tipo='recomendado'` en `partials/product_card.html` · Pruebas: `tests_pagina.py`.

## Límites y siguiente iteración

- **Pocos datos:** 19 compras limpias de 7 compradores. Las reglas están listas para cuando
  crezca el historial.
- **R13 usa los pedidos del propio estudiante** además de los de otros. Con más datos conviene
  usar solo los de otros (como Amazon).
- **A\*** (búsqueda heurística sobre la red semántica): siguiente PR.
- **Claude en la página:** cuando haya llave, la IA puede redactar explicaciones más naturales
  sobre las recomendaciones del motor (con caché para no pagar cada visita).
- **Rendimiento:** inferir para todos los usuarios toma ~1 s en la Raspberry. El motor es
  didáctico, no está optimizado (sin indexación ni red Rete). Con este catálogo es suficiente.

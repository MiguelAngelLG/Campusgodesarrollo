# Base de conocimiento: reglas de producción R01–R25

Las reglas nacen de las ideas de la [lluvia de ideas](lluvia_de_ideas.csv) que sobrevivieron al
[mapa conceptual](MAPAS.md). Están escritas sobre las ranuras de la red semántica: cada condición
lee hechos que ya existen en la base de datos o que el sistema calcula.

Versión de máquina: [`pweb/recomendador/reglas.csv`](../../pweb/recomendador/reglas.csv), que usa el motor de inferencia (ver [MOTOR.md](../recomendador/MOTOR.md)).

## Formato

```
ID | Prioridad | Tipo | CUANDO (condición sobre hechos) | ENTONCES (acción o conclusión) | Origen | Explicación (2ª persona)
```

- **Prioridad P5 → P1:** las P5 se evalúan primero y pueden anular a todas las demás (vetos).
  Las P1 se aplican al final (ordenamiento).
- **Tipo** (lo pide el examen U3–U4):
  - **Diagnóstico:** de una evidencia observada se concluye algo probable sobre el estudiante o
    los datos ("SI se observa X ENTONCES probablemente Y").
  - **Causal:** de una condición del mundo se sigue una acción o consecuencia ("SI X ENTONCES hacer Y").
  - **Veto:** restricción que bloquea una conclusión, sin importar quién la propuso.

## Tabla de reglas

| ID | P | Tipo | CUANDO | ENTONCES | Origen | Explicación |
|---|---|---|---|---|---|---|
| R01 | P4 | Diagnóstico | comprador de la compra = vendedor | la compra **no es evidencia de interés** (autocompra) | Muestreo 29-oct (8 de 31 compras) | "No contamos las compras de tus propios productos" |
| R02 | P4 | Diagnóstico | misma compra (comprador, producto, cantidad, importe) a ≤ 60 s de la anterior | es el **mismo pedido** repetido; cuenta una vez | Examen U1–U2 (compras 7, 8 y 9) | "Contamos una sola vez los pedidos enviados dos veces" |
| R03 | P2 | Diagnóstico | compras válidas del estudiante en la categoría C ≥ 3 | el estudiante es **frecuente** de C | Examen U1–U2 (R2) | "Compras seguido en C" |
| R04 | P2 | Diagnóstico | C tiene el mayor peso en el perfil (empate: mayor gasto) | C es la **categoría dominante** | Examen U1–U2 (R1) | "La mayoría de tus compras son de C" |
| R05 | P3 | Diagnóstico | el estudiante no tiene compras válidas | **arranque en frío**: perfil desconocido | Ejemplo NexTech (arranque en frío) | "Como aún no compras, te mostramos lo que más se compra en el campus" |
| R06 | P3 | Diagnóstico | 1 ≤ compras válidas ≤ 2 | **historial corto**: incertidumbre alta | Muestreo (6 de 7 compradores con una sola categoría) | "Todavía te conocemos poco; estas sugerencias pueden variar" |
| R07 | P2 | Diagnóstico | el producto P está en favoritos, el estudiante no lo ha comprado y P no es de prueba | **interés explícito** en P | eBay (lista y favoritos pesan más que una vista) | "Lo guardaste en tus favoritos" |
| R08 | P3 | Diagnóstico | mismo producto comprado ≥ 2 veces en comida o servicios | **consumo recurrente** de P | Lluvia de ideas (Campus 2) | "Lo compras seguido" |
| R09 | P3 | Diagnóstico | precio de P > 2 × ticket promedio del estudiante | P está **fuera de su rango habitual** | NexTech R08 (presupuesto) | "Es más caro de lo que sueles gastar" |
| R10 | P2 | Causal | C es dominante (R04) y P es de C | **recomendar** P | Examen U1–U2 (R1) | "Te lo recomendamos porque la mayoría de tus compras son de C" |
| R11 | P2 | Causal | el estudiante es frecuente de C (R03) | **multiplicar ×1.5** el peso de C | Examen U1–U2 (R2) | "Le damos más peso a C porque compras ahí seguido" |
| R12 | P2 | Causal | interés explícito en P (R07) | **recomendar** P | eBay (intención) | "Lo guardaste en tus favoritos y sigue disponible" |
| R13 | P3 | Causal | P y Q se compraron en el mismo pedido y el estudiante compró P | **recomendar** Q como complemento | Amazon (comprados juntos) | "Se suele comprar junto con P" |
| R14 | P3 | Causal | consumo recurrente de P (R08) | **sugerir recompra** de P | Lluvia de ideas (Comprador 5) | "¿Otra vez? Lo compras seguido" |
| R15 | P3 | Causal (no monótona) | arranque en frío (R05) | **recomendar los más comprados** del campus | Mercado Libre / comunidad | "Es de lo más comprado en el campus" |
| R16 | P1 | Causal (probabilística) | hay candidatos aceptados | **ordenar** por P(compra \| categoría) con suavizado de Laplace; con historial corto (R06) se marca confianza baja | Examen U1–U2 (R5) | "Ordenamos según lo que es más probable que te interese" |
| R17 | P5 | Veto | inventario de P = 0, estado ≠ disponible o P inactivo | **no recomendar** P | Examen U1–U2 (R3) | "Ya no tiene existencias" |
| R18 | P5 | Veto | el nombre de P es de prueba (sin letras o tecleo al azar) | **no recomendar** P | Examen U1–U2 (R4) | "No mostramos publicaciones de prueba" |
| R19 | P5 | Veto | vendedor de P = el estudiante | **no recomendar** P | Lluvia de ideas (Vendedor 1) | "Es una publicación tuya" |
| R20 | P5 | Veto (gobernanza) | la IA propone P y P viola R17, R18, R19 o R21, o no está entre los candidatos | **gana la regla**: se descarta P | NexTech R12 | "Revisamos cada sugerencia contra nuestras reglas" |
| R21 | P5 | Veto | el estudiante ya compró P y la categoría de P no es de consumo (comida o servicios) | **no recomendar** P | Prueba con compradores simulados (26-nov) | "Ya lo compraste; te mostramos otras opciones" |

| R22 | P2 | Causal (diversidad) | el estudiante tiene dominante D, compró en otra categoría C ≠ D y P es de C; en el orden, una categoría ocupa a lo más 3 de 5 lugares si hay candidatos de otras | **recomendar** P y **repartir** los lugares entre sus categorías | Evaluación 26-nov (retención) | "También compras en C; te mostramos algo de ahí" |

| R23 | P3 | Diagnóstico y causal (horario) | el estudiante compró P (comida o servicios) 2 o más veces en la franja F (mañana, mediodía, tarde o noche) **y** la consulta ocurre en la franja F | **hábito de horario**: recomendar P a esa hora | Anteproyecto (factor "horarios") | "Sueles comprarlo a esta hora (F)" |

| R24 | P3 | Causal (carrito) | Q se compró en el mismo pedido que P y el estudiante **tiene P en el carrito ahora** | **recomendar** Q como complemento de lo que está por comprar | Amazon (comprados juntos) + hecho volátil | "Va con P, que tienes en tu carrito" |
| R25 | P5 | Veto | P ya está en el carrito del estudiante | **no recomendar** P | Hecho volátil (carrito) | "Ya está en tu carrito" |

> **R21 se agregó el 26-nov** al probar el experto con compradores simulados: R10 y R13 volvían a
> ofrecer lo que el estudiante ya tenía (la memoria USB, el kit Arduino). En comida y servicios no
> aplica, porque ahí la recompra es justo lo que buscan R08 y R14.
>
> **R22 se agregó el 26-nov** a partir de la [evaluación](../recomendador/EVALUACION.md): el
> experto solo recomendaba la categoría dominante y fallaba con perfiles variados. Con R22 la
> retención por categoría subió de 59% a 72%.
>
> **R23 se agregó el 26-nov** para cubrir el factor **horarios** del anteproyecto. Usa el primer
> **hecho volátil** del sistema, `franja_actual(F)`, que sale de la hora de la consulta y no de la
> base: la misma memoria con otra hora da otra conclusión (razonamiento no monótono). Ejemplo:
> la Estudiante de la Cafetería recibe primero el café a las 8 y el burrito a la 1.
>
> **R24 y R25 se agregaron el 26-nov** con el segundo hecho volátil, `en_carrito(U, P)`: lo que
> el estudiante tiene en el carrito en ese momento (vive en el navegador y se sincroniza en la
> sesión, nunca en la base). Ejemplo: con "Bases de datos" en el carrito se recomienda "Redes de
> computadoras", que otro estudiante compró en el mismo pedido.

## Resumen por tipo

| Tipo | Reglas | Para el examen U3–U4 |
|---|---|---|
| Diagnóstico (9) | R01–R09 | Van de la **evidencia** (compras, favoritos, precios) a una **conclusión probable** sobre el estudiante o sobre los datos |
| Causal (8) | R10–R16, R22 | Van de una **condición** (perfil, pedido, arranque en frío, otras categorías) a una **acción** (recomendar, ponderar, ordenar, repartir) |
| Diagnóstico + causal (1) | R23 | Del **hábito** (a qué hora compra) y la **hora actual** (hecho volátil) a una **acción** (recomendar a esa hora) |
| Veto (6) | R17–R21, R25 | **Restricciones** que anulan cualquier impulso, incluso el de la IA |
| Causal con hecho volátil (1) | R24 | Del **carrito actual** a una **acción** (recomendar el complemento) |

Las reglas causales se **encadenan** sobre las conclusiones de diagnóstico: R04 → R10,
R03 → R11, R07 → R12, R08 → R14, R05 → R15 y R06 → R16. Esa es la arquitectura de un sistema de
producción: **memoria de trabajo → reglas que se disparan → nuevas conclusiones en la memoria →
más reglas**.

## Resolución de conflictos (agenda)

1. **Primero los vetos (P5).** Si R17, R18, R19, R20, R21 o R25 se cumplen, el producto queda fuera, aunque
   otras reglas lo impulsen.
2. **Luego, la prioridad.** La prioridad dice **cuándo** se aplica una regla, no cuánto vale la
   recomendación. El orden es P5 → P4 → P3 → P2 → P1: P4 limpia los hechos antes de diagnosticar,
   y los diagnósticos alimentan a las reglas causales.
3. **Un producto, una tarjeta.** Si un producto llega por varias reglas (por ejemplo R10 y R13),
   aparece una sola vez y su explicación junta todas las razones. Es el equivalente de `setof/3`.
   Cada regla extra **suma evidencia** al puntaje.
4. **Al final, el orden (P1).** R16 ordena lo que sobrevivió:
   `puntaje = P(compra | C) × (1 + 0.5 × (reglas que lo impulsan − 1))`, ×0.5 si R09 lo marca
   fuera de rango.
5. **Cupo por categoría (R22).** Al elegir los primeros lugares, una categoría ocupa a lo más
   3 de 5 (60 %) mientras haya candidatos de otras; si no hay, se completa con los mejores.

## Razonamiento no monótono e incertidumbre

- **No monótono (R15):** "a un estudiante sin compras se le recomiendan los populares" es una
  conclusión **por defecto**. En cuanto existe su primera compra válida, R05 deja de cumplirse,
  R15 se **retracta** y entran R04/R10. Agregar un hecho elimina una conclusión anterior: eso es
  lo que lo hace no monótono.
- **Probabilístico (R16):**
  `P(compra | C) = (compras en C + 1) / (compras totales + número de categorías)`.
  Con el suavizado de Laplace, una categoría sin compras no queda en cero, lo cual importa porque
  el historial es corto (R06).
- **Heurística A\*:** búsqueda de las rutas de menor costo en la red semántica (estudiante →
  categoría / favorito → producto → producto comprado junto). La arista estudiante → categoría
  cuesta 1 − P(compra | C), y la heurística de una categoría es su arista más barata hacia un
  producto, de modo que es admisible y consistente. Detalle y ejemplo real:
  [BUSQUEDA-A-ESTRELLA.md](../recomendador/BUSQUEDA-A-ESTRELLA.md).

## Cómo se usan hoy

| Regla | Implementada | Dónde |
|---|---|---|
| R01, R02, R18 | ✅ como limpieza de hechos | `pweb/recomendador/hechos.py` |
| R03, R04, R11 | ✅ en el perfil | `pweb/recomendador/perfil.py` |
| R17, R19 | ✅ como filtro de candidatos | `hechos.productos_candidatos`, `ia.candidatos_para` |
| R20 | 🟡 parcial (descarta productos inventados por la IA) | `pweb/recomendador/ia.py` |
| R05–R10, R12–R16 | ⏳ | Motor de inferencia V01 (fase 5) |

En la fase 5, todas pasan a la base de conocimiento declarativa del motor, con su ID, prioridad
y explicación. Así cada recomendación queda con su traza.

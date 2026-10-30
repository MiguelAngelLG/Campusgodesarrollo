# Modelado del conocimiento (Avance 2)

La cadena que pide el profesor, aplicada a Campus Go. Cada eslabón sale del anterior:

```
Lluvia de ideas → Mapa mental → Mapa conceptual → Red semántica → Autómata → Reglas → Motor
```

| Eslabón | Archivo | Contenido |
|---|---|---|
| 1. Lluvia de ideas | [lluvia_de_ideas.csv](lluvia_de_ideas.csv) | 10 temas × 5 ideas = **50 ideas**, cada una con 10 palabras asociadas (**500 palabras**) |
| 2. Mapa mental | [MAPAS.md §1](MAPAS.md#1-mapa-mental-de-qué-va-el-proyecto) | Núcleo + 8 ramas (pertenencia, sin verbos) |
| 3. Mapa conceptual | [MAPAS.md §2](MAPAS.md#2-mapa-conceptual-qué-causa-qué) | Conceptos unidos con verbos (causalidad) |
| 4. Red semántica | [MAPAS.md §3](MAPAS.md#3-red-semántica--ontología-marcos-y-ranuras) | 6 marcos con ranuras, taxonomía de 3 niveles, relaciones y hechos estilo Prolog |
| 5. Autómata | [AUTOMATA.md](AUTOMATA.md) | Autómata del dominio y del motor, más el **árbol de búsqueda** con datos reales |
| 6. Reglas | [REGLAS.md](REGLAS.md) · [reglas.csv](../../pweb/recomendador/reglas.csv) | **R01–R20** con prioridad, tipo (diagnóstico, causal, veto), origen y explicación; agenda; no monotonía e incertidumbre |
| 7. Motor | [MOTOR.md](../recomendador/MOTOR.md) | Motor de inferencia V01 en Python al estilo Prolog: backtracking, traza y explicación |

## Palabra ≠ idea

En la lluvia de ideas, **cada fila es una idea**: una proposición que se puede aceptar o rechazar
("Sin existencias no hay promesa honesta al estudiante"). Las **palabras** son las etiquetas que
esa idea agrupa ("existencias", "stock", "veto"…).

Las ideas que describen el ahora se vuelven **hechos**. Las que describen un hábito del experto se
vuelven **reglas**. Ejemplos:

- Inventario 1 → R17
- Comprador 2 → R03
- Experto 1 → R20

## ⚠️ Borrador: el equipo debe revisarlo y reescribirlo

Estos archivos se generaron con apoyo de IA a partir de los documentos del equipo, los datos
reales del muestreo y el ejemplo NexTech del profesor. El profesor **revisa el % de contenido
generado con IA**. Antes de entregarlos (PPT del Avance 2, documento final), el equipo debe:

1. **Leer y discutir cada idea y cada regla.** Aceptar, fusionar o descartar. Es la "adquisición
   de conocimiento" del sistema experto.
2. **Reescribir con sus palabras** los textos que vayan en el PPT y en el documento.
3. **Redibujar los mapas** en su herramienta, si lo prefieren (CmapTools, draw.io, Canva). Los
   diagramas de aquí son la referencia.

Si se cambia una regla, actualízala en `REGLAS.md` **y** en `pweb/recomendador/reglas.csv`. El
motor toma de ese CSV la prioridad, el tipo y la explicación; la condición está en
`pweb/recomendador/base_conocimiento.py`.

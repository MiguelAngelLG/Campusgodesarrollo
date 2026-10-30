# CONTEXTO MAESTRO — Campus Go · Proyecto final de Inteligencia Artificial (ITT · AD26)

> **Si eres un asistente de IA (Claude, ChatGPT, Gemini, Copilot…) o un integrante nuevo, lee esto
> primero.** Resume lo que exige el profesor, qué existe hoy en el repositorio, qué falta y en qué
> orden se va a construir. Antes de proponer o escribir código, ubica tu tarea en el plan (§8) y
> respeta las reglas de trabajo (§10).
>
> Última actualización: **29-oct-2026** · Fuente: material del Classroom del curso + estado del repo.
> Cuando el proyecto avance, actualiza §7 (diagnóstico) y §8 (plan) en el mismo Pull Request.

---

## 1. El proyecto en una frase

**Campus Go** es un marketplace universitario (Django + MariaDB, desplegado en una Raspberry Pi)
al que se le está integrando un **sistema experto que recomienda productos y explica por qué**,
a partir del historial de compras de cada estudiante.

La tienda es la base, no el problema. El problema es que el comprador solo navega el catálogo
completo, sin personalización. Ver [docs/materia-ia/](materia-ia/README.md) (anteproyecto y examen U1–U2)
y la [bitácora](materia-ia/BITACORA.md).

| Campo | Valor |
|---|---|
| Materia | Inteligencia Artificial (IA-ISC), serie SCC-1002SC8B, grupo **SB** |
| Institución | TecNM — Instituto Tecnológico de Tijuana, Depto. Sistemas y Computación |
| Profesor | Dr. Arnulfo Alanis Garza · periodo AD26 (ago–dic 2026) |
| Equipo | **Equipo 2 — Los Zonicos** (ver README para integrantes y roles) |
| Nomenclatura de entregas | `Equipo2-<Concepto><N>-GrupoSB.<ext>` (varios archivos → `.zip`/`.rar`) |

---

## 2. Qué espera el profesor (lo no negociable)

**No se espera un modelo de machine learning entrenado.** Se espera un **Sistema Basado en
Conocimiento (SBC) / Sistema Experto** construido por etapas: **hechos + reglas + motor de
inferencia que explora un árbol de búsqueda (backtracking) y explica sus conclusiones**, apoyado
con IA generativa para adquirir y organizar el conocimiento.

> **Herramienta:** el curso enseña estos conceptos con **Prolog**, pero Prolog es el *modelo
> conceptual*, no un requisito de herramienta (confirmado por el líder del equipo, 29-oct-2026).
> **Campus Go implementa el sistema experto en Python**, dentro de Django, respetando la forma de
> Prolog: hechos declarados, reglas separadas del motor, búsqueda con backtracking y traza del
> árbol de inferencia.

### 2.1 La cadena obligatoria (no se salta ningún eslabón)

```
Lluvia de IDEAS (proposiciones) + PALABRAS asociadas
  → Mapa mental (pertenencia, sin verbos)
  → Mapa conceptual (conceptos unidos con VERBOS = causalidad; es lo "compilable")
  → Red semántica / ontología (marcos y ranuras, taxonomía)
  → Autómata (estados y transiciones del proceso del dominio)
  → Reglas de producción SI–ENTONCES (ID, prioridad, explicación)
  → Base de conocimiento + memoria de trabajo (hechos) + motor de inferencia (estilo Prolog, en Python)
  → Heurísticas y búsqueda (A*, búsqueda local) + razonamiento no monótono y probabilístico
  → Interfaz + módulo de explicación ("¿por qué concluyó X?")
```

**Palabra ≠ idea.** Una *palabra* es una etiqueta ("existencias") y no dispara reglas. Una *idea*
es una proposición verdadera o falsa ("sin existencias no hay promesa honesta"). Una idea es
candidata a **hecho** si describe el ahora, o a **regla** si describe un hábito del experto.
*"Un filtro sobre un CSV no razona; razona cuando una idea se vuelve SI condición ENTONCES acción."*

### 2.2 Componentes mínimos de un sistema experto (Giarratano y Riley)

Sin los cuatro primeros "no es experto, es un filtro":

1. **Base de conocimiento:** reglas SI-ENTONCES y marcos/taxonomía, editable sin tocar el motor.
2. **Memoria de trabajo:** hechos verdaderos en el instante de la consulta (el caso).
3. **Motor de inferencia:** hacia adelante (hechos → conclusiones) y/o hacia atrás (meta → hechos; el de Prolog).
4. **Módulo de explicación:** "¿por qué X?" e idealmente "¿por qué no Y?" (tradición MYCIN).
5. **Agenda / resolución de conflictos:** prioridad, especificidad, recencia, vetos.
6. **Adquisición de conocimiento:** lluvia de ideas, documentos fuente, IA generativa.
7. **Interfaz:** entran hechos y salen conclusiones con explicación.

### 2.3 El modelo de Prolog (concepto a conservar, implementado en Python)

Lo que enseñó el curso con Prolog, y que el motor de Campus Go debe reproducir:

- **Hechos** declarados (`producto(15, cables_ethernet).`) y **reglas** `cabeza :- cuerpo.`
  (`:-` = "si", `,` = "y", varias cláusulas = "o"), con variables que se ligan a valores.
- **Unificación y backtracking:** se prueban los hechos en orden y las metas de izquierda a derecha;
  si algo falla, se deshace la ligadura y se prueba la siguiente opción. Los duplicados se controlan
  (`X \= Y`, `setof/3`).
- **El árbol de búsqueda:** cada consulta genera un árbol con ramas que tienen éxito y ramas que
  fallan (ejemplo "Simpson backtracking autómata": `?- hermano(bart, Y).`). **Mostrar ese árbol es
  la evidencia clave.**
- Ejemplo base: familia Simpson (`progenitor/2` → `padre/2`, `hermano/2`, `abuelo/2`). El proyecto
  hace lo mismo con su dominio: `compro(U, P)`, `categoria(P, C)`, etc. → `recomendable(U, P)`.

**En Campus Go:**
- los hechos salen de la BD;
- las reglas viven en una base de conocimiento declarativa, separada del motor;
- el motor en Python resuelve metas con backtracking y guarda la **traza del árbol** (qué regla
  se probó, qué ligó, qué falló y por qué).

Esa traza alimenta el módulo de explicación y la evidencia de cada consulta: consulta + árbol +
explicación de cada regla, el mismo formato que la tarea de Prolog.

### 2.4 Exámenes (se desarrollan **sobre el proyecto**, en formato Springer)

| Examen | Temas | Fecha |
|---|---|---|
| U1–U2 ✅ | SBC (sistema experto), mapa conceptual, red semántica | 2 oct |
| **U3–U4** | **Reglas de producción**, su sintaxis, su **semántica** (conocimiento **causal** y de **diagnóstico**) y la **arquitectura de un sistema de producción** | **3 dic** |

- **Causal:** SI condición del mundo ENTONCES consecuencia
  ("SI inventario = 0 ENTONCES no se puede prometer el producto").
- **Diagnóstico:** SI se observa X ENTONCES probablemente Y
  ("SI compró 3+ veces en comida ENTONCES probablemente es consumidor frecuente de comida en campus").

### 2.5 IA generativa: apoyo, no autor

*"Trabajos/tareas/proyecto final generados con IA — se revisará el %."* La IA ayuda a generar mapas,
redes y borradores, pero **el texto entregado debe ser propio y reescrito por el equipo**.

---

## 3. El modelo a imitar: "NexTech Store" (ejemplo del profesor)

El ejemplo completo del profesor es **una tienda en línea con un sistema experto que recomienda y
vende**: el mismo tipo de dominio que Campus Go. Hay que replicar su estructura con nuestros datos.

| Bloque | NexTech | Campus Go (equivalente) |
|---|---|---|
| Datos = memoria de hechos | CSV de 120 productos (precio, stock, rating, devoluciones…) | MariaDB: `productos`, `compra_realizada`, `usuarios`, `favoritos`, `carrito` (ver `pweb/recomendador/hechos.py`) |
| Lluvia de ideas | 50 ideas en 10 temas (5 c/u) × ~10 palabras = 500 palabras | Pendiente (ver §8). Temas sugeridos: Producto, Comprador, Vendedor, Recomendador, Venta, Experto, Datos, Inventario, Confianza, Vida en el campus |
| Tres mapas | Lluvia → mapa mental (8 ramas) → mapa conceptual con verbos | Mapa conceptual y red semántica ya entregados en U1–U2; falta mapa mental y pasar el conceptual a verbos |
| Documentos base | Amazon, eBay, Alibaba, Mercado Libre: "no copiamos la marca, copiamos el mecanismo" | Amazon (comprados juntos), Mercado Libre (reputación relativa), Facebook Marketplace / marketplaces universitarios (cercanía, entrega en campus) |
| Base de conocimiento | **20 reglas R01–R20** con ID, prioridad P1–P5, CUANDO/ENTONCES, origen y frase en 2ª persona | Hoy R1–R5 (examen U1–U2). Hay que ampliarlas a ~20 con el mismo formato |
| Gobernanza | **R12: si el modelo y una regla de veto chocan, gana la regla** | El sistema experto gobierna a Claude: sus recomendaciones pasan por los vetos (inventario, nombres de prueba, productos propios…) |
| Arquitectura | 4 capas: Hechos → Experto → Ranking → Venta | Hechos (BD) → Experto (motor de reglas) → Ranking (Bayes / IA) → Interfaz (Django) |
| Inferencia de ejemplo | 3 perfiles con las reglas que disparan y por qué | Usuarios reales del muestreo: Usuario_21 (variado), Usuario_13 (tecnología), usuario sin compras (arranque en frío) |
| Entregables | CSV de datos, `lluvia_de_ideas_500.csv`, `base_conocimiento.xlsx`, `sistema_experto.py`, docx de documentos base | Equivalentes: exportación de hechos (`muestreo`), lluvia de ideas, tabla de reglas, motor en `pweb/recomendador/` con traza del árbol |

Formato de cada regla (copiar tal cual):

```
ID  | Prioridad | CUANDO (condición sobre hechos) | ENTONCES (acción)              | Origen      | Explicación (2ª persona)
R06 | P3        | inventario = 0                  | no recomendar; ofrecer otro    | Operaciones | "Te mostramos una alternativa porque este ya no tiene existencias"
```

- **Ontología mínima:** marcos *Producto*, *Perfil* (comprador) y *Compra*, más una taxonomía de
  3 niveles (categoría → producto → oferta del vendedor).
- **Hechos persistentes** (filas de la BD) contra **volátiles** (sesión, carrito, mes, producto que
  se está viendo). Si cambian los hechos, no cambia la regla.
- **NexTech también usa un recomendador estadístico** (popularidad + precio + contenido). Ese
  recomendador no sustituye al experto: el experto lo gobierna.

---

## 4. Entregas y calendario

| Fecha | Entrega | Contenido exigido |
|---|---|---|
| 1 oct ✅ | Avance 1 | Análisis de símbolos: requerimientos + solución preliminar + PPT |
| 2 oct ✅ | Examen U1–U2 | SBC, mapa conceptual, red semántica (formato Springer) |
| **5 nov** | **Avance 2** | "Contemplando que ya se cuenta con la **red semántica y autómata**, presentar la **V01** de su desarrollo" + PPT |
| **12 nov** | **Google Site** (por equipo) | Sitio público del proyecto, con redacción cuidada, integrantes y serie |
| **26 nov** | **Avance 3** | Desarrollo en **versión beta** |
| **27 nov** | **Documentación completa** | Plantilla **Springer** (§5) |
| **30 nov – 2 dic** | **Presentación final** | 20 min máximo, portada impresa |
| **3 dic** | **Examen U3–U4** | §2.4 |

**La entrega final debe anexar:**
- el documento en PDF y DOC;
- el **código completo en un folder**, no pegado en Word: este repositorio;
- el PPT y los medios audiovisuales;
- un **`.txt` con la URL** del folder compartido;
- la portada: nombre del proyecto, número de equipo, líder con correo, integrantes con correo y serie.

Solo un integrante sube la entrega. Como extra se sugiere un avatar con IA (HeyGen, Synthesia…).

**Ponderación:** Exámenes 20 · Participación 5 · Investigaciones 25 · **Proyecto 50**. El proyecto
se divide en Anteproyecto 10, Proyecto 20, Avances 20, Documento final 10 y Presentación 10.

---

## 5. Estructura obligatoria del documento final (plantilla Springer)

```
Título · Resumen · Introducción · Formulación del problema · Antecedentes · Justificación
Objetivos (general y específicos) · Metas · Estado del arte
Impacto/beneficio (sector productivo o generación de conocimiento)
Desarrollo
  Análisis: mapa conceptual, requerimientos, procedimientos, modelo de ciclo de vida,
            instrumentos de medición, modelado del sistema, metodología, análisis de datos para la BD, mockups
  Diseño: desarrollo de la metodología, rutinas, módulo de datos, modelo del dominio, modelo de BD, mockups
  Modelo de desarrollo de software (prototipo)
  Implementación: control de versiones, pruebas
  Instalación · Uso y mantenimiento
Vinculación con los sectores de la sociedad · Entregables · Lugar de desarrollo · Colaboradores
Programa de actividades · Referencias (IEEE o APA 7) · Glosario · Anexos   (+ portada con integrantes)
```

El anteproyecto ya entregado se **reutiliza y actualiza**, no se reescribe de cero.

**Dónde sale cada sección de este repo:**

| Sección | Dónde está |
|---|---|
| Control de versiones y pruebas | GitHub, los PR y `.github/workflows/` |
| Instalación | `CONTRIBUTING.md` y `docs/ACCESO-EXTERNO.md` |
| Uso y mantenimiento | `docs/ROLLBACK.md` y `docs/recomendador/` |
| Análisis de datos | `docs/recomendador/HECHOS-Y-LIMPIEZA.md` |
| Modelo de BD | `.devcontainer/schema.sql` |

---

## 6. Qué existe hoy en el repositorio

| Pieza | Dónde | Notas |
|---|---|---|
| Marketplace (catálogo, carrito, checkout, historial, favoritos, publicar, inventario, admin, perfil) | `pweb/proyectof/`, `pweb/templates/` | Django 6 + MariaDB, SQL directo, modelos `managed=False` |
| Hechos: historial limpio + productos candidatos | `pweb/recomendador/hechos.py` | Limpia autocompras, nombres de prueba (R4) y checkouts repetidos; candidatos con R3 |
| Perfil de consumo con R2 | `pweb/recomendador/perfil.py` · página *Mi perfil* | Peso por categoría, dominante, frecuentes |
| Integración con Claude | `pweb/recomendador/ia.py` · `manage.py probar_ia` | Lista; falta la llave (`.env`) |
| Comandos de análisis | `manage.py muestreo`, `manage.py perfil` | Exportan sin datos personales |
| Pruebas automáticas | `pweb/*/tests*.py` · `.github/workflows/pruebas.yml` | Corren en cada PR |
| Despliegue y versiones | `.github/workflows/deploy.yml`, `rollback.yml` | Al aceptar un PR se actualiza la Raspberry |
| Entregables de la materia | `docs/materia-ia/` | Anteproyecto, examen U1–U2, base de conocimiento, bitácora |

---

## 7. Diagnóstico contra los requisitos (29-oct-2026)

✅ Cumple · 🟡 Parcial o planteado · ❌ Falta

**Modelado del conocimiento**

| Requisito | Estado | Evidencia o comentario |
|---|---|---|
| Lluvia de ideas (proposiciones por tema + campo de palabras) | 🟡 | `docs/modelado/lluvia_de_ideas.csv`: 50 ideas × 10 palabras (borrador, falta revisión del equipo) |
| Mapa mental | 🟡 | `docs/modelado/MAPAS.md` §1 (borrador) |
| Mapa conceptual con verbos | 🟡 | `docs/modelado/MAPAS.md` §2, con nexos verbales (borrador) |
| Red semántica / ontología (marcos y ranuras) | 🟡 | `docs/modelado/MAPAS.md` §3: 6 marcos, taxonomía, hechos estilo Prolog (borrador) |
| Autómata del proceso del dominio | 🟡 | `docs/modelado/AUTOMATA.md`: dominio, motor y árbol de búsqueda real (borrador) |
| Documentos base (mecanismos, no marcas) | 🟡 | Columna *Origen* de `docs/modelado/REGLAS.md`; falta un documento con las fuentes |

**Sistema experto**

| Requisito | Estado | Evidencia o comentario |
|---|---|---|
| Fuente de hechos mapeada (persistentes y volátiles) | 🟡 | `hechos.py` (persistentes); faltan los volátiles (sesión, carrito, producto visto) |
| Base de conocimiento declarativa, separada del motor | ✅ | `base_conocimiento.py` + `reglas.csv` |
| Tabla de ~20 reglas (ID, prioridad, CUANDO/ENTONCES, origen, explicación) | 🟡 | `docs/modelado/REGLAS.md` y `reglas.csv`: R01–R20 (borrador) |
| Reglas causales y de diagnóstico | 🟡 | 9 de diagnóstico, 7 causales, 4 vetos (`REGLAS.md`) |
| Resolución de conflictos / veto (tipo R12) | ✅ | Agenda y vetos en el motor; R20: la IA solo elige entre candidatos aprobados por el motor |
| Motor de inferencia con backtracking y árbol de búsqueda | ✅ | `pweb/recomendador/motor.py` (unificación, backtracking, traza de 4 puertos), probado con la familia Simpson |
| Módulo de explicación | ✅ | "¿Por qué?" en cada tarjeta y "¿por qué no?" en la página *Para ti* y en `manage.py inferir` |
| Heurística / búsqueda (A* o local) | ✅ | A* sobre la red semántica con heurística admisible y consistente (`busqueda.py`, página *Para ti*, `manage.py astar`) |
| Incertidumbre (Bayes / factores de certeza) | ✅ | R16: P(compra \| categoría) con Laplace; confianza baja con historial corto (R06) |
| Interfaz con hechos de entrada y conclusiones explicadas | ✅ | "Recomendado para ti" en el catálogo y la página *Para ti* (diagnóstico, recomendaciones, árbol) |
| 3+ casos de inferencia con traza | ✅ | `docs/recomendador/MOTOR.md`: Usuario_13, Usuario_21 y Usuario_9 (arranque en frío) |
| Evidencia de consultas (árbol de búsqueda) | 🟡 | `inferir --arbol` genera el árbol; faltan las capturas para el reporte |

**Ingeniería y entregables**

| Requisito | Estado | Evidencia o comentario |
|---|---|---|
| Control de versiones y pruebas | ✅ | GitHub + PR + pruebas automáticas + despliegue con rollback |
| Instalación, uso y mantenimiento documentados | 🟡 | `CONTRIBUTING.md`, `docs/`; falta una guía de instalación desde cero |
| Requerimientos, ciclo de vida, modelo del dominio y de BD, mockups | 🟡 | `schema.sql` existe; lo demás va en el documento final |
| PPT Avance 2 (V01) · beta para Avance 3 | ❌ | — |
| Google Site | ❌ | 12 nov |
| Documento final Springer | ❌ | 27 nov |

**Desalineación principal:** las reglas existen como filtros dentro del código y la IA (Claude) iba
a ser el motor. Lo que el profesor evalúa es un **sistema experto explícito**: reglas con ID,
prioridad y explicación; un motor que razone sobre hechos con backtracking; y la traza del árbol.

**Reorientación:**
- Se conserva todo lo construido. `hechos.py` y `perfil.py` pasan a ser la **memoria de trabajo**.
- Se agrega un **motor de reglas en Python, al estilo Prolog**, con una base de conocimiento
  declarativa.
- Claude queda como capa de ranking y redacción, **gobernada** por las reglas de veto (patrón R12).

---

## 8. Plan reorientado (por entrega)

Arquitectura objetivo:

```
01 HECHOS (MariaDB → hechos.py / perfil.py → memoria de trabajo)
     productos, compras limpias, perfil de consumo, favoritos, carrito, sesión
02 EXPERTO (Python, estilo Prolog: base de conocimiento declarativa + motor con backtracking)
     ~20 reglas R01–R20 con prioridad, vetos y explicación; causales y de diagnóstico; traza del árbol
03 RANKING (Python)
     Bayes P(compra | categoría) con suavizado · búsqueda A* sobre la red semántica · Claude (opcional)
04 INTERFAZ (Django)
     "Recomendado para ti" con "¿por qué?" · Mi perfil · comandos de consulta
```

| Entrega | Tareas | Responsable sugerido |
|---|---|---|
| **Avance 2 · 5 nov** | Lluvia de ideas (CSV idea/tema/palabras), mapa mental, mapa conceptual con verbos, red semántica como marcos, **autómata** del flujo de compra/recomendación, tabla R01–R20, **motor V01** (base de conocimiento + backtracking + traza del árbol) con consultas de ejemplo, PPT V01 | Modelado: Dulce, Ariana · Motor: Marcos, Miguel · Datos: Juan Martín |
| **Google Site · 12 nov** | Sitio con descripción, integrantes, serie, avances y enlaces | Ariana (redacción), todos revisan |
| **Avance 3 · 26 nov (beta)** | "Recomendado para ti" con "¿por qué?" en la página; Bayes; A*; veto del experto sobre Claude; 3 casos de inferencia con traza | Marcos, Miguel |
| **Documento · 27 nov** | Springer con las secciones de §5, reutilizando anteproyecto, examen, bitácora y `docs/` | Ariana, Dulce |
| **Presentación · 30 nov–2 dic** | PPT final, demo en vivo, portada, `.txt` con URL | Todos |
| **Examen U3–U4 · 3 dic** | Reglas de producción, sintaxis, semántica causal/diagnóstico, arquitectura, usando las reglas reales del proyecto | Todos |

Ver la [bitácora](materia-ia/BITACORA.md) para el avance de cada fase.

---

## 9. Conocimiento ya definido (punto de partida de R01–R20)

Del examen U1–U2 (documento 04):

| Regla | CUANDO | ENTONCES |
|---|---|---|
| R1 | categoría dominante del usuario = C y producto activo de categoría C | recomendar el producto |
| R2 | compras del usuario en una categoría ≥ 3 | aumentar el peso de esa categoría (×1.5) |
| R3 | inventario del producto = 0 | no recomendar |
| R4 | nombre del producto ∈ nombres de prueba | excluir |
| R5 | incertidumbre | ordenar por P(compra \| categoría) (Bayes) |

Hechos reales útiles (29-oct, ver `docs/recomendador/`):
- de 31 compras quedan **19 limpias** de 7 compradores;
- 8 son autocompras;
- **Usuario_21** es el único perfil variado (R2 en servicios y tecnología);
- los demás compraron en una sola categoría. Por eso hace falta resolver el **arranque en frío**
  y el **historial corto**.

---

## 10. Reglas de trabajo para personas y asistentes de IA

1. **Todo cambio entra por Pull Request** a `main`, desde una rama del repo (no fork). Las pruebas
   automáticas deben pasar. Al aceptar el PR, la Raspberry se actualiza sola. Ver `CONTRIBUTING.md`.
2. **No romper lo que funciona.** La tienda está en uso. Lo nuevo se agrega por capas
   (`pweb/recomendador/`) y la página nunca debe caerse si el experto o la IA fallan.
3. **Nunca borrar ni modificar datos reales para "limpiar".** La limpieza se hace al leer
   (`hechos.py`).
4. **Secretos fuera del código.** Llaves de API solo en `.env` (está en `.gitignore`). Nunca en
   commits, issues ni chats.
5. **Privacidad.** Exportaciones y prompts usan `Usuario_<id>`, nunca nombres ni correos.
6. **Cada regla lleva ID, prioridad y explicación**, y va en la base de conocimiento declarativa
   que usa el motor, no como un `if` suelto en una vista. No hace falta Prolog: se conserva su forma.
7. **Documenta lo que construyes:** una entrada en `docs/materia-ia/BITACORA.md` y, si aplica, un
   documento en `docs/recomendador/`. Lo que no está documentado no cuenta para el reporte.
8. **Pruebas para lo nuevo**, sin llamar a APIs de pago (usa clientes falsos).
9. **Idioma:** español en código (nombres), comentarios, documentación y textos de la página.
10. **Contenido de entregables:** la IA genera borradores; el equipo los revisa y reescribe (§2.5).

**Cómo usar este documento con una IA:** pégalo completo (o pídele que lea este archivo) junto con
la tarea concreta. Ejemplo: *"Con este contexto, genera la tabla R01–R20 para Campus Go a partir de
los hechos de `hechos.py`, indicando si cada regla es causal o de diagnóstico"*.

---

## 11. Material de apoyo del curso (Classroom, no está en el repo)

- **Esencial:**
  - NexTech (pptx de 38 diapositivas, el modelo a imitar);
  - "puntos desarrollo doc final" (§5);
  - exámenes U1–U2 y U3–U4;
  - criterios de evaluación;
  - "Reglas Prolog";
  - `simpson familia-prolog-2.txt`.
- **Prolog y SBC** (referencia del modelo conceptual):
  - Introducción a Prolog y programación lógica;
  - backtracking y "Simpson backtracking autómata";
  - lógica de primer orden a Prolog;
  - Bratko, *Prolog Programming for AI* (capítulos de A*, sistemas expertos e incertidumbre).
- **Formato:** plantilla Springer `splnproc1703.docm`.
- **Teoría:** historia de la IA, infografía IA 2026, Minsky, *La máquina emocional*.

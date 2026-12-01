# Guía para revisar el código de Campus Go

**Equipo 2 — Los Zonicos** · Inteligencia Artificial · Serie SCC-1002SC8B · Grupo SB ·
Dr. Arnulfo Alanis Garza · Agosto–Diciembre 2026

Campus Go es un marketplace universitario (Python + Django 6 + MariaDB, desplegado en una
Raspberry Pi) con un **sistema experto que recomienda productos y explica por qué**. El sistema
experto está escrito en Python con la forma de Prolog: hechos declarados, reglas separadas del
motor, backtracking y traza del árbol de búsqueda.

Cada enlace abre el archivo en la línea donde empieza esa parte.

## 1. Orden sugerido de lectura (10 minutos)

| # | Archivo | Qué contiene |
|---|---|---|
| 1 | [pweb/pweb/urls.py](pweb/pweb/urls.py) | El "index": todas las páginas del sitio |
| 2 | [pweb/recomendador/motor.py](pweb/recomendador/motor.py) | Motor de inferencia estilo Prolog |
| 3 | [pweb/recomendador/base_conocimiento.py](pweb/recomendador/base_conocimiento.py) | Reglas R01–R25 escritas como cláusulas |
| 4 | [pweb/recomendador/reglas.csv](pweb/recomendador/reglas.csv) | Tabla de reglas: ID, prioridad, tipo y explicación |
| 5 | [pweb/recomendador/memoria.py](pweb/recomendador/memoria.py) | Memoria de trabajo: hechos desde la BD |
| 6 | [pweb/recomendador/experto.py](pweb/recomendador/experto.py) | Consulta, Bayes y explicación |
| 7 | [pweb/recomendador/views.py](pweb/recomendador/views.py) | Página *Para ti*, lo que ve el usuario |

## 2. Punto de entrada (el "index" del programa)

Django no tiene un `index.php`. La entrada se reparte así:

- [pweb/manage.py](pweb/manage.py) arranca el servidor con `python manage.py runserver 0.0.0.0:8000`.
- [pweb/pweb/settings.py](pweb/pweb/settings.py) configura MariaDB y las apps `proyectof` (tienda) y
  `recomendador` (sistema experto). Las llaves secretas se leen de un `.env` que no está en el repositorio.
- [pweb/pweb/urls.py](pweb/pweb/urls.py) es la tabla de rutas. Cada dirección del sitio apunta a una función:

| Ruta | Función |
|---|---|
| `/` | [`login_view`](pweb/proyectof/views.py#L91): pantalla de inicio |
| `/catalogo` | [`catalogo`](pweb/proyectof/views.py#L246): incluye "Recomendado para ti" |
| `/para-ti/` | [`para_ti`](pweb/recomendador/views.py#L89): el sistema experto en pantalla |
| `/para-ti/?arbol=1` | la misma página, mostrando el árbol de búsqueda |
| `/para-ti/ia/` | [`sugerencia_ia`](pweb/recomendador/views.py#L136): IA gobernada por la regla R20 |

Plantillas principales:

- [base.html](pweb/templates/base.html), plantilla común;
- [index.html](pweb/templates/proyectof/index.html), índice de la tienda;
- [catalogo.html](pweb/templates/proyectof/catalogo.html);
- [para_ti.html](pweb/templates/recomendador/para_ti.html);
- [product_card.html](pweb/templates/partials/product_card.html#L49), tarjeta de producto con el "¿Por qué?".

## 3. El sistema experto ([pweb/recomendador/](pweb/recomendador/))

El sistema se organiza en cuatro capas:

```
01 HECHOS     hechos.py, perfil.py, memoria.py      MariaDB → memoria de trabajo
02 EXPERTO    motor.py + base_conocimiento.py + reglas.csv
03 RANKING    experto.py (Bayes, R16) · busqueda.py (A*) · ia.py (IA opcional, R20)
04 INTERFAZ   views.py + templates/recomendador/para_ti.html
```

### 3.1 Motor de inferencia, equivalente a Prolog ([motor.py](pweb/recomendador/motor.py))

| Línea | Elemento | Equivalente en Prolog |
|---|---|---|
| [L21](pweb/recomendador/motor.py#L21) | `class Var` | variables lógicas `X`, `Y` |
| [L59](pweb/recomendador/motor.py#L59) | `class Motor` | guarda los hechos y las cláusulas `cabeza :- cuerpo` |
| [L66](pweb/recomendador/motor.py#L66) | `hecho(...)` | `compro(21, 15).` |
| [L69](pweb/recomendador/motor.py#L69) | `regla(...)` | `cabeza :- meta1, meta2.` |
| [L74](pweb/recomendador/motor.py#L74) | `consultar(...)` | `?- meta.` |
| [L92](pweb/recomendador/motor.py#L92) | `_probar(...)` | resuelve las metas de izquierda a derecha |
| [L107](pweb/recomendador/motor.py#L107) | `_alternativas(...)` | **backtracking**: prueba cada cláusula en orden y, si falla, deshace la ligadura y pasa a la siguiente |
| [L129](pweb/recomendador/motor.py#L129) | `_evento(...)` | traza de 4 puertos CALL / EXIT / FAIL / REDO, que forma el árbol |
| [L149](pweb/recomendador/motor.py#L149) | `unificar(...)` | unificación |
| [L261](pweb/recomendador/motor.py#L261) | `_no(...)` | negación por falla `\+` |

La prueba de que se comporta como Prolog es el ejemplo de la familia Simpson
(`progenitor/2`, `hermano/2`, `abuelo/2`), en
[tests_motor.py#L33](pweb/recomendador/tests_motor.py#L33).

### 3.2 Base de conocimiento ([base_conocimiento.py](pweb/recomendador/base_conocimiento.py) + [reglas.csv](pweb/recomendador/reglas.csv))

Las reglas están separadas del motor, así que se pueden cambiar sin tocar `motor.py`.

- [L74](pweb/recomendador/base_conocimiento.py#L74) **Diagnóstico** (R03, R05–R09, R23): de la evidencia a una conclusión.
- [L100](pweb/recomendador/base_conocimiento.py#L100) **Causales** (R10, R12–R15, R22–R24): de una condición a una acción.
- [L132](pweb/recomendador/base_conocimiento.py#L132) **Vetos** de prioridad P5 (R17, R18, R19, R21, R25): anulan cualquier impulso.
- [L144](pweb/recomendador/base_conocimiento.py#L144) **Meta principal:**
  `recomendable(U, P, R, D) :- impulsa(U, P, R, D), \+ vetado(U, P, _).`

En `reglas.csv`, cada regla tiene las columnas `id | prioridad | tipo | cuando | entonces | origen | explicacion`.
La explicación es la frase en segunda persona que ve el usuario. La misma tabla está documentada en
[docs/modelado/REGLAS.md](docs/modelado/REGLAS.md).

### 3.3 Memoria de trabajo (hechos)

- [hechos.py](pweb/recomendador/hechos.py) lee las compras y los productos de MariaDB y los limpia al
  leerlos, sin borrar datos: descarta autocompras (R01), pedidos repetidos (R02) y nombres de prueba (R18).
- [perfil.py](pweb/recomendador/perfil.py) arma el perfil de consumo: peso por categoría, categoría
  dominante y compras frecuentes (R04, R11).
- [memoria.py](pweb/recomendador/memoria.py) convierte todo en hechos del motor: `compra/4`,
  `categoria/2`, `disponible/1`, `favorito/2`, `en_carrito/2` y `franja_actual/1`.

Los hechos persistentes son las filas de la BD; los volátiles son el carrito y la hora del día.

### 3.4 Inferencia, ranking y explicación ([experto.py](pweb/recomendador/experto.py))

- [L69](pweb/recomendador/experto.py#L69) `probabilidad_bayes`: R16, P(compra | categoría) con suavizado de Laplace.
- [L97](pweb/recomendador/experto.py#L97) `inferir`: la función principal. Carga los hechos, consulta
  `recomendable/4`, ordena el resultado y explica cada producto.
- [L139](pweb/recomendador/experto.py#L139) `repartir`: R22, un cupo por categoría para dar variedad.
- [L158](pweb/recomendador/experto.py#L158) `candidatos_aprobados`: los productos que ningún veto bloquea.
  Es la única lista que puede usar la IA.
- [L167](pweb/recomendador/experto.py#L167) `por_que_no`: el módulo "¿por qué no me recomiendas X?".

### 3.5 Búsqueda heurística e IA

- [busqueda.py#L87](pweb/recomendador/busqueda.py#L87) `construir_grafo`: la red semántica
  estudiante → categorías → productos.
- [busqueda.py#L119](pweb/recomendador/busqueda.py#L119) `a_estrella`: A\* con heurística admisible y consistente.
- [ia.py#L343](pweb/recomendador/ia.py#L343) `recomendar_con_ia`: la IA generativa solo elige entre los
  candidatos que aprobó el experto.
- [ia.py#L311](pweb/recomendador/ia.py#L311) `interpretar_respuesta`: descarta cualquier producto no
  aprobado. Así se cumple R20: si la IA y un veto chocan, gana el veto.

## 4. Comandos de consulta (como la consola de Prolog)

Los comandos están en [pweb/recomendador/management/commands/](pweb/recomendador/management/commands/)
y se ejecutan dentro de `pweb/`:

```bash
python manage.py inferir 21 --arbol             # consulta al experto e imprime el árbol de búsqueda
python manage.py inferir 21 --por-que-no 15     # ¿por qué NO se recomienda el producto 15?
python manage.py astar 21 --traza               # ruta A* y orden de expansión de los nodos
python manage.py perfil                         # perfiles de consumo (Usuario_<id>, sin datos personales)
python manage.py evaluar                        # métricas del recomendador
python manage.py probar_ia 21 --simular         # prueba la capa de IA sin gastar API
```

## 5. La tienda ([pweb/proyectof/](pweb/proyectof/))

[views.py](pweb/proyectof/views.py) contiene las páginas de la tienda:

- [login](pweb/proyectof/views.py#L91) y [registro](pweb/proyectof/views.py#L123);
- [perfil](pweb/proyectof/views.py#L168);
- [catálogo](pweb/proyectof/views.py#L246) y [favoritos](pweb/proyectof/views.py#L266);
- [mis compras](pweb/proyectof/views.py#L388), [checkout](pweb/proyectof/views.py#L462) y
  [publicar producto](pweb/proyectof/views.py#L626);
- [mis ventas](pweb/proyectof/views.py#L705) y [administrar usuarios](pweb/proyectof/views.py#L843).

El modelo de la base de datos está en [.devcontainer/schema.sql](.devcontainer/schema.sql).

## 6. Pruebas, control de versiones y despliegue

- **Pruebas automáticas:**
  - [tests_motor.py](pweb/recomendador/tests_motor.py) cubre el motor (con la familia Simpson), la base
    de conocimiento y el experto.
  - [tests_busqueda.py](pweb/recomendador/tests_busqueda.py) cubre A\*.
  - [tests_ia.py](pweb/recomendador/tests_ia.py) prueba la IA con un cliente falso, sin APIs de pago.
  - [tests_pagina.py](pweb/recomendador/tests_pagina.py) cubre la página *Para ti*.
  - Las de la tienda están en `pweb/proyectof/tests*.py`.
  - Se ejecutan con `python manage.py test proyectof recomendador --noinput`.
- **GitHub Actions:**
  - [pruebas.yml](.github/workflows/pruebas.yml) corre las pruebas en cada Pull Request.
  - [deploy.yml](.github/workflows/deploy.yml) actualiza la Raspberry al aceptar un PR.
  - [rollback.yml](.github/workflows/rollback.yml) regresa a una versión anterior.
- **Historial:** todo cambio entró por Pull Request. Puede consultarse en las pestañas *Pull requests* y *Commits*.

## 7. Documentación

- [docs/CONTEXTO_MAESTRO.md](docs/CONTEXTO_MAESTRO.md): requisitos, diagnóstico y plan.
- [docs/modelado/](docs/modelado/):
  - [lluvia de ideas](docs/modelado/lluvia_de_ideas.csv);
  - [mapas mental, conceptual y red semántica](docs/modelado/MAPAS.md);
  - [autómatas](docs/modelado/AUTOMATA.md);
  - [reglas](docs/modelado/REGLAS.md).
- [docs/recomendador/MOTOR.md](docs/recomendador/MOTOR.md): cómo funciona el motor, con 3 casos de inferencia con traza.
- [docs/recomendador/](docs/recomendador/): A\*, hechos y limpieza, perfil de consumo, IA y evaluación.
- [docs/materia-ia/BITACORA.md](docs/materia-ia/BITACORA.md): bitácora de avances.
- [CONTRIBUTING.md](CONTRIBUTING.md): instalación y forma de trabajo.

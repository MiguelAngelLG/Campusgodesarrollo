# Bitácora de avances

Registro de lo que se ha hecho en el proyecto y que todavía no aparece en los entregables
(documentos 01–05). Cada entrada indica a qué etapa de la metodología corresponde y en qué
Pull Request (PR) quedó, para poder citarlo en los reportes de avance.

| Fecha | Avance | Etapa | PR |
|---|---|---|---|
| 28/10/2026 | Repositorio en GitHub, Codespaces y despliegue automático a la Raspberry | 1 | #1 |
| 28/10/2026 | Acceso por IP local, desde Codespaces y desde internet (Cloudflare) | 1 | #2, #3 |
| 28/10/2026 | Versiones de cada despliegue, respaldo de la BD y rollback | 1 | #4 |
| 28/10/2026 | Rediseño de las templates con plantilla base y componentes | 7 (base) | #5 |
| 29/10/2026 | Registro, perfil con foto, login sin rol, seguridad y pruebas automáticas | 1, 3, 8 (base) | #6 |
| 29/10/2026 | Entregables de la materia y README del proyecto | — | #7 |
| 29/10/2026 | Primer PR de un integrante (Marcos) desplegado con éxito | 1 | #8 |
| 29/10/2026 | Fase 1 del recomendador: hechos y limpieza de datos, comando `muestreo` | 3–4 | #10 |
| 29/10/2026 | Fase 2 del recomendador: perfil de consumo con R2, visible en *Mi perfil* | 5 | #11 |
| 29/10/2026 | Fase 3 del recomendador: integración con Claude lista (falta la llave) | 4 | #12 |
| 29/10/2026 | Fase 4: modelado del conocimiento (lluvia de ideas, mapas, red semántica, autómatas, reglas R01–R20) | 6 | #14 |
| 29/10/2026 | Fase 5: motor de inferencia V01 (estilo Prolog en Python, backtracking, traza, porqué y por qué no) | 6 | #15 |
| 30/10/2026 | Fase 6: el sistema experto en la página ("Recomendado para ti", página *Para ti*) y R20 sobre la IA | 7 | #16 |
| 30/10/2026 | Búsqueda heurística A* sobre la red semántica | 6 | #17 |
| 30/10/2026 | Copia de pruebas anonimizada y recorrido de calidad (celular, favoritos, carrito, compra) | 8 | #18 |
| 10/11/2026 | Diseño claro "Mercado Campus" (azul y blanco, encabezado con buscador) | 7 | #19 |
| 12/11/2026 | Ajustes al diseño: búsqueda con resultados arriba y menú completo en celular | 7 | #20 |
| 12/11/2026 | Login sin cuentas de prueba (antes de enlazar la tienda desde el Google Site) | 1 | #21 |

---

## 1. Preparación de la plataforma (etapa 1)

La metodología pedía "preparar la plataforma en GitHub". Ahora el equipo trabaja así:

```
Integrante (Codespaces) → rama → Pull Request → pruebas automáticas
        → el líder acepta → GitHub Actions actualiza la Raspberry → versión etiquetada
```

- **Repositorio privado** `MiguelAngelLG/Campusgodesarrollo`, unido con el historial que ya
  existía en la Raspberry (no se perdió nada).
- **Codespaces** (`.devcontainer/`): cualquier integrante abre el proyecto en el navegador con
  Python, Django y una MariaDB de prueba con la misma estructura que la real (`schema.sql`),
  sin instalar nada en su computadora.
- **Despliegue automático** (`.github/workflows/deploy.yml`): la Raspberry tiene un *runner* de
  GitHub Actions. Al aceptar un PR:
  1. respalda la base de datos en `~/respaldos/` (guarda los 15 más recientes);
  2. actualiza el código e instala dependencias;
  3. revisa el proyecto con `manage.py check`;
  4. etiqueta la versión (`deploy-AAAA-MM-DD-HHMM-commit`) o, si algo falla, regresa sola a la anterior.
- **Rollback manual** (`rollback.yml`): desde la pestaña *Actions* se regresa a cualquier versión
  etiquetada. Ver [ROLLBACK.md](../ROLLBACK.md).
- **Acceso externo**: túnel temporal de Cloudflare para que el equipo y el profesor vean la página
  fuera de la red local. Ver [ACCESO-EXTERNO.md](../ACCESO-EXTERNO.md).
- **Arranque automático**: al reiniciar la Raspberry se levantan solos el servidor de Django,
  el túnel y el runner.
- **Problema resuelto**: el runner aparecía desconectado porque la Raspberry no tiene salida por
  IPv6; se configuró para usar solo IPv4.

## 2. Mejoras a la plataforma base

### Diseño (PR #5)
- Todas las páginas heredan de `base.html` → `app_base.html` (con menú lateral) o `auth_base.html`
  (login y registro). El HTML común se escribe una sola vez.
- Componentes reutilizables (`partials/`): menú lateral, tarjeta de producto, avatar y mensajes.
  La **tarjeta de producto** es la que después mostrará las recomendaciones (etapa 7).
- Hoja de estilos única: `static/proyectof/campusgo.css`.

### Cuenta y seguridad (PR #6)
- **Registro** de usuarios nuevos, **perfil** con foto y cambio de contraseña, **cerrar sesión**.
- El login ya no pide el rol: se toma de la base de datos.
- Imágenes validadas (tipo real del archivo y tamaño máximo de 5 MB).
- Favoritos solo se modifican por POST (un enlace externo no puede cambiarlos).
- Un producto que ya tiene ventas no se borra: se desactiva. Así **no se pierde el historial**
  que necesita el recomendador.
- El estado de un producto publicado se guarda con los valores que acepta la BD
  (antes fallaba al publicar).
- Errores registrados con `logging` en lugar de `print`.

## 3. Relación con el muestreo de datos (etapa 3)

La presentación del examen (documento 05) encontró problemas en los datos. Lo que ya cambió:

| Observación del muestreo | Qué se hizo |
|---|---|
| Checkouts repetidos (compras 7, 8 y 9) | El botón de confirmar compra se desactiva mientras se procesa. Ya no se generan duplicados desde la página. |
| El perfil se basa en `compra_realizada` | Los productos vendidos se desactivan en vez de borrarse, así el historial queda completo. |
| Nombres de prueba y cuentas de demostración | Se filtran al leer los datos (fase 1, regla R4). Ver la sección 7. |

## 4. Pruebas y evaluación (base para la etapa 8)

- **19 pruebas automáticas** (`pweb/proyectof/tests.py`): login, registro, perfil,
  favoritos y publicación/eliminación de productos.
- Se ejecutan en cada PR (`.github/workflows/pruebas.yml`) sobre una base de datos temporal:
  no tocan la base real. Si fallan, el PR muestra una cruz roja antes de aceptarlo.
- Esta misma infraestructura servirá para probar el recomendador.

## 5. Estado actualizado de la metodología

| Etapa | Estado según el examen | Estado actual |
|---|---|---|
| 1. Preparación de la plataforma | ✅ Realizada | ✅ Ampliada: Codespaces, CI/CD, versiones, acceso externo |
| 2. Análisis de la base de datos | ✅ Realizada | ✅ Realizada |
| 3. Selección y preparación de datos | ✅ Realizada | ✅ Se corrigió la causa de los checkouts repetidos |
| 4. Pruebas con la API de IA | 🔄 En curso | 🔄 En curso |
| 5. Perfil de consumo | ⏳ Pendiente | ✅ Realizada (fase 2) |
| 6. Desarrollo del recomendador | ⏳ Pendiente | 🟡 Motor V01 listo (fase 5); falta llevarlo a la página |
| 7. Integración con Campus Go | ⏳ Pendiente | ✅ "Recomendado para ti" y página *Para ti* (fase 6) |
| 8. Pruebas y evaluación | ⏳ Pendiente | 🟡 Base lista (pruebas automáticas) |

## 6. Plan de implementación del recomendador

| Fase | Contenido | Etapa | Meta |
|---|---|---|---|
| 0 | Esta bitácora | — | Avance 2 (5 nov) |
| 1 | ✅ Hechos y limpieza de datos (`hechos.py`, R4, duplicados, comando `muestreo`) | 3–4 | Avance 2 |
| 2 | ✅ Perfil de consumo (pesos por categoría, R2) visible en *Mi perfil* | 5 | Avance 2 |
| 3 | 🟡 Pruebas con la API de IA (comando `probar_ia`, llave fuera del código): lista, falta la llave | 4 | Avance 2 |
| 4 | 🟡 Modelado para Avance 2 (borrador para revisión del equipo): lluvia de ideas, mapa mental, mapa conceptual con verbos, red semántica como marcos, **autómata**, tabla R01–R20 (causales y de diagnóstico) | 6 | Avance 2 (5 nov) |
| 5 | ✅ **Motor de inferencia V01** en Python al estilo Prolog: base de conocimiento declarativa, backtracking, traza del árbol de búsqueda y explicación | 6 | Avance 2 (5 nov) |
| 6 | ✅ Integración en la página: "Recomendado para ti" con "¿por qué?", página *Para ti*, veto del experto sobre la IA (R20) y búsqueda A* | 6–7 | Avance 3 (26 nov) |
| 7 | Evaluación: 3+ casos con traza, hit rate y precisión@k (reglas vs. Bayes vs. IA) | 8 | Documento final (27 nov) |

Cada fase agrega su entrada a esta bitácora.

> **Reorientación (29/10/2026):** se revisó el material del Classroom (ejemplo NexTech del profesor,
> exámenes, criterios). El proyecto debe mostrar un **sistema experto explícito**: reglas con ID,
> prioridad y explicación; un motor con backtracking; y el árbol de búsqueda. El curso usa Prolog
> como modelo conceptual, pero el motor se implementa en Python. Lo construido en las fases 1–3 se
> conserva como memoria de trabajo. Detalle en [CONTEXTO_MAESTRO.md](../CONTEXTO_MAESTRO.md).

---

## 7. Fase 1 — Hechos y limpieza de datos (etapas 3 y 4)

Detalle completo: [docs/recomendador/HECHOS-Y-LIMPIEZA.md](../recomendador/HECHOS-Y-LIMPIEZA.md).

- Nueva app de Django `pweb/recomendador/`, separada de la tienda. Contendrá todo el sistema experto.
- `hechos.py` obtiene los **hechos** del sistema experto: el historial limpio de cada usuario
  (`compra_realizada`) y los productos candidatos (R3: con inventario; R4: sin nombres de prueba).
- La limpieza se hace **al leer**, sin borrar nada de la base. Criterios: autocompras, nombres
  de prueba, checkouts repetidos (60 s) y, opcionalmente, cuentas de demostración.
- Comando `python manage.py muestreo`: hace el muestreo de forma **repetible** y lo exporta a
  JSON o CSV sin datos personales (usuarios como `Usuario_<id>`).
- **Hallazgo nuevo:** 8 de las 31 compras son *autocompras* (el vendedor se compró a sí mismo).
- **Resultado:** de 31 compras registradas quedan **19 limpias** de 7 compradores. El historial es
  corto, lo que justifica usar Bayes con suavizado en el motor de inferencia.
- 11 pruebas automáticas nuevas (detección de nombres de prueba con los nombres reales,
  duplicados, cuentas demo, candidatos y exportación sin datos personales).
- Se corrigió un riesgo en el corredor de pruebas: si solo se ejecutaban pruebas sin base de
  datos, podía cargar el esquema (con `DROP TABLE`) en la base real.

## 8. Fase 2 — Perfil de consumo (etapa 5)

Detalle completo: [docs/recomendador/PERFIL-DE-CONSUMO.md](../recomendador/PERFIL-DE-CONSUMO.md).

- `perfil.py` calcula, para cada usuario, compras, gasto, ticket promedio, el **peso de cada
  categoría** y su categoría dominante, a partir del historial limpio de la fase 1.
- El peso es la proporción de **compras** por categoría (no de unidades ni de dinero), para
  que un pedido grande o un producto caro no dominen el perfil.
- **Regla R2 implementada:** con 3 o más compras en una categoría, su peso se multiplica por 1.5.
- El perfil se muestra en **Mi perfil** ("Tu perfil de consumo"), con una barra por categoría y
  la etiqueta *Frecuente* cuando aplica R2.
- Comando `python manage.py perfil` para obtener los perfiles reales para los reportes.
- **Resultado:** 7 usuarios con perfil. Solo Usuario_21 tiene un perfil variado (6 categorías,
  R2 en servicios y tecnología); los demás compraron en una sola categoría. Esto confirma que el
  motor necesitará popularidad y Bayes para los historiales cortos.
- 7 pruebas automáticas nuevas (pesos, R2, desempates, usuario sin compras, la página y el comando).

## 9. Fase 3 — Integración con la API de Claude (etapa 4)

Detalle completo: [docs/recomendador/API-IA.md](../recomendador/API-IA.md).

- `ia.py` envía a Claude el perfil de consumo y los productos candidatos, con las reglas R1–R5
  en las instrucciones. Recibe las recomendaciones en **JSON con formato garantizado**
  (*structured outputs*): producto, razón y confianza.
- **Validación:** el código descarta productos inventados, repetidos o fuera de los candidatos.
  La IA no puede recomendar algo que no existe ni los productos del propio usuario.
- **Privacidad:** a la API solo van categorías, pesos y nombres de productos; nunca nombres ni
  correos de usuarios.
- **Llave fuera del código:** la llave va en un archivo `.env` de la Raspberry que no se sube a
  GitHub (plantilla en `.env.example`). Sin llave, la IA queda desactivada y la página sigue igual.
- Comando `python manage.py probar_ia`: con `--simular` muestra la solicitud y su costo sin
  gastar; las llamadas reales se guardan como evidencia (tokens, costo, recomendaciones).
- **Verificado sin llave:** se probó el SDK oficial (`anthropic` 2.3.0) contra una API falsa local.
  La solicitud llega bien formada y la respuesta se interpreta y valida.
- 8 pruebas automáticas nuevas, todas con un cliente falso: nunca gastan créditos.
- **Pendiente:** cargar créditos, crear la llave y correr las primeras pruebas reales.

## 10. Fase 4 — Modelado del conocimiento (Avance 2)

Detalle completo: [docs/modelado/](../modelado/README.md). Es un **borrador** que el equipo debe
revisar y reescribir antes de entregarlo.

- **Lluvia de ideas** (`lluvia_de_ideas.csv`): 10 temas × 5 ideas = 50 ideas, cada una con 10
  palabras asociadas (500 palabras). Sigue el formato del ejemplo NexTech del profesor.
- **Mapa mental** (8 ramas, pertenencia) y **mapa conceptual** (los mismos conceptos unidos con
  verbos: *realiza*, *alimenta*, *activa*, *bloquea*, *gobierna*…).
- **Red semántica:** 6 marcos con sus ranuras (Estudiante, Producto, Compra, Perfil,
  Recomendación, Regla), con la fuente de cada ranura (persistente o volátil), taxonomía de 3
  niveles y hechos estilo Prolog.
- **Autómatas:** el del dominio (estados del estudiante en Campus Go y los hechos que genera cada
  transición) y el del motor de inferencia (con el estado de **backtracking**). Incluye el
  **árbol de búsqueda real** de `recomendable(usuario_13, P)`: 2 éxitos y 3 ramas que fallan por R18.
- **Reglas R01–R20** (`REGLAS.md` y `reglas.csv`): 9 de diagnóstico, 7 causales y 4 vetos. Cada
  una con prioridad P1–P5, origen y explicación en segunda persona. Se documentan también la
  agenda de conflictos, la regla no monótona (R15), la probabilística (R16, Bayes con Laplace) y
  la de gobernanza sobre la IA (R20).
- Las reglas usan datos reales: hay 6 pedidos con varios productos (base de R13, "comprados juntos")
  y 7 usuarios con favoritos (base de R07 y R12).
- Los 6 diagramas se validaron con Mermaid 11: todos se dibujan sin errores.

## 11. Fase 5 — Motor de inferencia V01 (etapa 6)

Detalle completo: [docs/recomendador/MOTOR.md](../recomendador/MOTOR.md).

- **Motor estilo Prolog en Python** (`motor.py`): hechos, reglas con variables, unificación,
  **backtracking**, negación por falla, `contar` y la **traza de 4 puertos** (CALL, EXIT, REDO,
  FAIL), que es el árbol de búsqueda. Se comprobó con el ejemplo de la familia Simpson del curso:
  da las mismas respuestas que Prolog.
- **Base de conocimiento separada del motor** (`base_conocimiento.py` + `reglas.csv`): las reglas
  R03, R05–R10, R12–R15 y R17–R19 escritas como cláusulas. R01, R02, R04 y R11 llegan como hechos
  ya concluidos.
- **Memoria de trabajo** (`memoria.py`): convierte la BD en hechos. Incluye 6 pedidos con varios
  productos ("comprados juntos"), favoritos y los productos más populares del campus.
- **Ranking R16:** Bayes con suavizado de Laplace. Cada regla extra suma evidencia y R09 (fuera de
  rango) baja el puntaje sin vetar.
- **Explicación:** cada recomendación lleva las frases de las reglas que la produjeron, y
  `--por-que-no` dice qué veto bloquea un producto (MYCIN).
- **3 casos reales documentados:**
  - Usuario_13: historial corto;
  - Usuario_21: varias reglas a la vez, con R09 ponderando;
  - Usuario_9: arranque en frío y retracción no monótona de R15.
- 11 pruebas automáticas nuevas (motor, cada regla, no monotonía, sistema experto con BD y comando).
- Correcciones al modelado:
  - la prioridad indica el orden de la agenda, no el valor de la recomendación;
  - R07 ignora favoritos con nombre de prueba;
  - R12 recomienda solo el favorito.

## 12. Fase 6 — El sistema experto en la página (etapa 7)

Detalle completo: [docs/recomendador/MOTOR.md § En la página](../recomendador/MOTOR.md#en-la-página-fase-6).

- **Catálogo:** sección "✨ Recomendado para ti" con hasta 4 productos. Cada tarjeta muestra la
  razón principal y un "¿Por qué?" desplegable con las reglas que se dispararon (ID + frase) y la
  confianza.
- **Página "Para ti"** (en el menú):
  - lo que el sistema diagnosticó del estudiante;
  - sus recomendaciones;
  - un formulario "¿Por qué no me recomiendan…?" que responde con el veto que lo bloquea (MYCIN);
  - los 5 pasos de la decisión;
  - el **árbol de búsqueda** coloreado (CALL/EXIT/REDO/FAIL), listo para la demostración en clase.
- **R20 implementada:** la IA (Claude) solo puede elegir entre los productos que el motor aprobó.
  Las reglas gobiernan a la IA, como pide el ejemplo NexTech.
- **Tolerancia a fallas:** si el motor falla, el catálogo funciona igual, sin la sección.
- 6 pruebas nuevas (catálogo, falla del motor, página, "por qué no", árbol, sesión y R20).

## 13. Búsqueda heurística A* (etapa 6)

Detalle completo: [docs/recomendador/BUSQUEDA-A-ESTRELLA.md](../recomendador/BUSQUEDA-A-ESTRELLA.md).

- A* busca las **rutas de menor costo** desde el estudiante hasta productos que el motor aprueba,
  recorriendo la red semántica: categorías (costo 1 − P(compra | C)), favoritos, populares y
  productos comprados juntos.
- **Heurística admisible y consistente:** el costo mínimo de una categoría a sus productos. Las
  pruebas automáticas lo comprueban contra Dijkstra.
- **Ejemplo real (Usuario_13):** expande 16 de 40 nodos. Además de lo que recomienda el motor,
  descubre **Hamburguesas** por la cadena favorito (inactivo) → comprado junto, algo que ninguna
  regla individual recorre.
- Se ve en la página *Para ti* (rutas y tabla de expansiones g, h, f) y con `manage.py astar`.
- 5 pruebas nuevas.

## 14. Copia de pruebas y recorrido de calidad (etapa 8)

Detalle completo: [docs/PRUEBAS-DEMO.md](../PRUEBAS-DEMO.md).

- **Copia de pruebas** en la Raspberry (`campusgo_demo`): datos reales con los usuarios
  anonimizados y una contraseña de prueba. Sirve para probar como comprador, vendedor y
  administrador sin tocar la base real.
- Las pruebas automáticas ahora **también corren en la Raspberry**, no solo en GitHub.
- **Recorrido completo** en escritorio y celular. Se corrigieron 13 hallazgos, entre ellos:
  - desbordes en celular;
  - catálogo 64 % más corto en celular (2 columnas);
  - favoritos sin recargar y con estado visible;
  - tope de inventario en el carrito;
  - **bloqueo de autocompras**, la causa de 8 de las 31 compras ruidosas del muestreo;
  - mensajes de compra claros, confirmación y versión de la hoja de estilos.
- **Pendientes documentados:** pedidos recibidos para el vendedor (la función más importante que
  falta), zona horaria de la Raspberry, límite de intentos de inicio de sesión y edición de
  usuarios por el administrador.
- 8 pruebas nuevas (75 en total).
- **Segunda ronda (mismo PR #18):**
  - **pedidos por entregar** para el vendedor, con punto de entrega, botón "Marcar como entregado"
    y contador en el menú;
  - estado de entrega en *Mis compras*;
  - **límite de 5 intentos** de inicio de sesión;
  - el administrador puede **cambiar roles y activar o desactivar** cuentas;
  - inventario sin regresar arriba;
  - script para poner la Raspberry en hora de Tijuana.

  85 pruebas en total.

## 15. Diseño claro "Mercado Campus"

El equipo eligió la propuesta 2 de `docs/diseno/` (entre la 2 y la 4) para cambiar la página del
tema oscuro a un diseño claro en azul y blanco, con la forma de comprar de un marketplace.

- **Encabezado azul** en lugar de la barra lateral (`partials/encabezado.html`): marca, buscador
  grande, usuario y un menú horizontal con los mismos enlaces por rol y el contador de pedidos.
  En celular el buscador baja a su propia fila y el menú se desliza de lado.
- **Buscador global:** desde cualquier página manda a `catalogo?q=`; dentro del catálogo filtra
  sin recargar. Sustituye al buscador que estaba dentro del catálogo.
- **Colores solo con variables** en `campusgo.css` (fondo gris claro, tarjetas blancas, azul de
  acción, verde de entrega). Se quitaron los colores fijos del tema oscuro del CSS y de las
  plantillas de catálogo, checkout, perfil, registro y *Para ti*.
- **Tarjetas estilo tienda:** precio grande y la línea "Entrega en el campus" en verde.
- **Login y registro** sobre fondo azul con la tarjeta en blanco.
- El sistema experto sigue igual de visible: "Recomendado para ti", "¿Por qué?", "¿Por qué no?",
  A* y el árbol de búsqueda (con verde para lo que se cumple y rojo para lo que falla).

Sin cambios en vistas, reglas ni base de datos; las pruebas existentes no cambian.

## 16. Ajustes al diseño "Mercado Campus" tras la revisión

Al probar el PR del diseño claro en la copia de pruebas (computadora a 1366 px y celular a 390 px)
salieron tres detalles, que se corrigen aquí:

- **La búsqueda sube los resultados:** al escribir en el buscador dentro del catálogo se ocultan
  las estadísticas y "Recomendado para ti", y aparece el título *Resultados para «…»*. Antes los
  resultados quedaban abajo y parecía que no pasaba nada. Al borrar el texto vuelve todo.
- **Menú completo en celular:** el menú se acomoda en renglones en lugar de deslizarse de lado,
  así "Vender", "Mis productos" y el contador de pedidos pendientes siempre se ven. En celular el
  encabezado deja de ser fijo para no tapar la página.
- Se borró `partials/sidebar.html`, que ya no usaba ninguna plantilla.

## 17. Login sin cuentas de prueba

El login tenía botones de "Cuentas de prueba" (Cliente, Vendedor y Admin) que llenaban el correo
y la contraseña. Servían para probar, pero la página es pública: cualquiera que la abriera podía
entrar con esas cuentas, incluida la de administrador. Antes de enlazar la tienda desde el
Google Site se quitaron los botones y su script, y una prueba revisa que no vuelvan.

Para probar ahora se usa la copia de pruebas anonimizada (`docs/PRUEBAS-DEMO.md`). Si esas cuentas
existen en la base de datos real, su contraseña se cambia aparte, porque estuvo
publicada en el código de la página.

## 18. Limpieza del catálogo y catálogo simulado (25-nov-2026)

El catálogo real tenía 18 productos activos, varios sin sentido (generados al probar), y solo uno
en tecnología y uno en libros: el experto casi no tenía de dónde recomendar. Decisión del
administrador del equipo, en un entorno controlado:

- **Respaldo previo** en la Raspberry: `~/respaldos/campusgo-2026-11-25-2347-antes-limpieza.sql.gz`.
- **Se desactivaron 10 productos** (`activo = 0`, no se borraron, para conservar ventas,
  compras y favoritos):
  - nombres de prueba que R18 ya detecta: 11, 12, 32, 35, 44, 45;
  - bromas o contenido inapropiado: 13, 14, 42, 47.
  Es una excepción explícita a la regla 3 del contexto maestro (limpiar al leer): el catálogo es
  lo que ve el usuario, no solo la entrada del experto.
- **Catálogo simulado:** 100 productos realistas de campus con precio en pesos, inventario y
  descripción, de 2 vendedores simulados (`@campusgo.test`):
  - *TecnoPapelería Campus*: 22 de tecnología, 18 de libros y 10 de otros;
  - *Tienda del Campus*: 22 de comida, 14 de ropa y 14 de servicios.
  Datos en `pweb/proyectof/datos/catalogo_simulado.csv`; se cargan con
  `python manage.py cargar_catalogo` (no duplica si se corre otra vez). Las contraseñas de los
  vendedores son aleatorias y se guardan solo en `~/.campusgo_vendedores_simulados` (permisos 600).
- **Fotos:** cada producto simulado tiene una foto de stock con licencia **CC0 o de dominio
  público** (no piden crédito), buscada en Openverse y revisada a mano para que corresponda al
  producto. Están recortadas a 800×600 en `pweb/proyectof/datos/imagenes/` (5.4 MB) y su origen
  queda en `imagenes/CREDITOS.csv`. El comando las copia a `MEDIA_ROOT/productos/` y solo las
  asigna a productos que no tienen imagen.
- Resultado: **112 productos activos** (23 tecnología, 19 libros, 27 comida, 17 ropa,
  15 servicios, 11 otros). Pruebas nuevas en `proyectof/tests_catalogo.py`: 95 en total.

## 19. Compradores simulados con perfiles claros (26-nov-2026)

Con el catálogo listo faltaban historiales: casi todos los compradores reales compraron en una
sola categoría. Se agregan 5 compradores simulados (`@campusgo.test`), cada uno pensado para
disparar reglas distintas del experto:

| Comprador | Historial | Reglas que dispara |
|---|---|---|
| Estudiante de Sistemas | 8 compras (6 de tecnología), un pedido con Kit Arduino + Multímetro, 2 favoritos | R04 y R03 en tecnología, R07, R10, R13 |
| Estudiante de la Cafetería | 9 compras de comida y una impresión; café americano 3 veces y burrito 2 | R04, R03, R07/R12, R08/R14 (recompra), R13 |
| Estudiante Variado | 10 compras: 4 de tecnología, 3 de libros, 2 de servicios y 1 de ropa | R03 en tecnología y en libros, R07, R13 (Multímetro, comprado junto al Kit Arduino) |
| Estudiante de Primer Semestre | 2 compras en un solo pedido | R06 (historial corto, confianza baja) |
| Estudiante de Nuevo Ingreso | sin compras | R05 y R15 (arranque en frío: lo más comprado) |

- Datos en `pweb/proyectof/datos/compras_simuladas.csv` (fechas de septiembre a noviembre); se
  cargan con `python manage.py cargar_compras` después de `cargar_catalogo`. No duplica si se
  corre otra vez.
- Las compras se registran como en el checkout (`ventas` como *completada* y `compra_realizada`).
  No se descuenta inventario: es historial anterior a las existencias actuales.
- Respaldo previo en la Raspberry: `~/respaldos/campusgo-antes-compras-simuladas.sql.gz`.
- Pruebas en `proyectof/tests_compras.py`: revisan que cada perfil dispare sus reglas.
  104 pruebas en total.

**Hallazgo y regla nueva R21:** al probar los perfiles, el experto recomendaba productos que el
estudiante ya compró (la Memoria USB y el Mouse al Estudiante de Sistemas, la Libreta al de
Primer Semestre): R10 y R13 no revisan el historial. Se agrega el veto **R21** (P5): *si el
estudiante ya compró P y P no es de consumo (comida o servicios), no recomendar P* — "Ya lo
compraste; te mostramos otras opciones". En comida y servicios no aplica, porque ahí la recompra
es lo que buscan R08 y R14.

- Cláusula en `base_conocimiento.py`, fila en `reglas.csv` y en `docs/modelado/REGLAS.md`
  (ahora 5 vetos: R17–R21). Como es un veto, también lo respetan "¿por qué no?", la búsqueda A*
  y la lista de candidatos que puede usar la IA (R20).
- Cuatro pruebas existentes esperaban que a Ana se le recomendaran los cables que ya había
  comprado; ahora esperan el Mouse y que "¿por qué no?" responda R21. Pruebas nuevas de R21 en
  `tests_motor.py` y `tests_compras.py`. 106 pruebas en total.

## 20. Primeras pruebas reales con una API de IA: Gemini (26-nov-2026)

Objetivo 4 del anteproyecto ("experimentar con una API de IA"). La integración con Claude estaba
lista desde la fase 3, pero sin llave nunca se había probado de verdad. Por recomendación del
profesor se usó una **API gratuita: Gemini** (Google AI Studio, sin tarjeta).

- `ia.py` ahora elige proveedor (`gemini` o `claude`) según la llave del `.env`. Gemini se llama
  por REST sin dependencias nuevas y, si un modelo está saturado, prueba el siguiente
  (`gemini-3.5-flash` → `gemini-3.5-flash-lite`).
- **Gobernanza igual que antes (R20):** la IA solo elige entre los candidatos que aprobó el
  experto (sin R17, R18, R19 ni R21) y todo lo que proponga fuera se descarta.
- **Resultado de la primera corrida** (5 compradores simulados): recomendaciones coherentes
  con cada perfil (tecnología al de Sistemas, comida y bebidas a la Cafetería, papelería al de
  Primer Semestre, básicos del campus al de Nuevo Ingreso); **0 descartes por R20**. El modelo
  Flash estaba saturado 4 de 5 veces y respondió Flash-Lite. Tardó 15–60 s por consulta.
- Pruebas nuevas con un cliente falso de Gemini (nunca llaman a la API): respaldo entre
  modelos, llave inválida, respuesta bloqueada o cortada, esquema y que la llave no vaya en la
  URL. Detalle en `docs/recomendador/API-IA.md`.
- **En la página:** *Para ti* tiene la sección "🤖 Sugerencia de la IA (BETA)" con un botón que
  pide la sugerencia aparte (`/para-ti/ia/`), la muestra con foto, razón, confianza y botón para
  agregar al carrito, y la guarda 30 minutos en caché. Si la IA no responde, la página sigue con
  el sistema experto. Se probó en local con el Estudiante de Sistemas: respondió Flash-Lite con
  5 productos de tecnología y servicios, sin descartes. 116 pruebas en total.

## 21. Evaluación del recomendador (26-nov-2026)

Objetivo 7 y etapa 8 del anteproyecto. Nuevo comando `manage.py evaluar` que mide, con los 5
compradores simulados, la **coherencia**, las **repetidas**, la **explicación**, la
**variedad** y una **prueba de retención** (*leave-one-out*: esconder cada compra y ver si el
experto la habría recomendado). Con `--ia` compara contra Gemini.

- Experto: coherencia 100%, 100% explicadas, 0 repetidas; retención 59% por categoría y 24%
  por producto (29 compras escondidas).
- Debilidad encontrada: poca variedad (1 categoría por estudiante), por eso falla con el perfil
  variado y con historial corto. La IA, con los mismos candidatos, mezcla de 2 a 4 categorías y
  R20 no tuvo que descartar nada.
- Para la prueba se agregó `ocultar` a `cargar_memoria` (no escribe en la base). 6 pruebas
  nuevas; 122 en total. Resultados y conclusiones en `docs/recomendador/EVALUACION.md`.

## 22. Regla de diversidad R22 (26-nov-2026)

Mejora que salió de la evaluación (§21). **R22** (P2, causal) tiene dos partes:

- **Cláusula:** `impulsa(U, P, 'R22', C) :- dominante(U, D), categoria_del_campus(C), C \= D,
  compro_en(U, C), categoria(P, C).` Sus otras categorías también cuentan.
- **Cupo en el orden** (`experto.repartir`): una categoría ocupa a lo más 3 de 5 lugares si
  hay candidatos de otras; si no, se completa con los mejores.

Resultado con `manage.py evaluar --simulados`: 2 categorías por estudiante (antes 1), coherencia
100%, 0 repetidas, **retención por categoría 59% → 72%** (Variado 3 → 7 de 10) y retención por
producto 24% → 17% (equilibrio precisión–diversidad). Una prueba del motor cambió: el producto
de comida que el estudiante recompra ahora llega por R14 y también por R22. 125 pruebas en
total. Tabla completa en `EVALUACION.md`.

## 23. Factor de horarios R23 y primer hecho volátil (26-nov-2026)

El anteproyecto pide considerar "progresivamente factores como… **horarios**". Se agrega:

- **Hecho volátil** `franja_actual(F)`: la franja del día de la consulta (mañana 6–11,
  mediodía 11–15, tarde 15–20, noche 20–6), en la zona del campus (`ZONA_CAMPUS`,
  America/Tijuana). Es el primer hecho que no sale de la base, como pide el contexto maestro.
- **Hecho** `compra_franja(U, Id, P, F)` por cada compra, con la hora tal como la guarda la base
  (MariaDB ya está en la zona de Tijuana).
- **R23** (P3, diagnóstico y causal): si compró el mismo producto de comida o servicios 2+ veces
  en la franja F y la consulta es en F, se impulsa P: "Sueles comprarlo a esta hora (F)". También
  aparece en el diagnóstico de *Para ti*, y el paso "Hechos" muestra la franja de la consulta.

Ejemplo: la Estudiante de la Cafetería recibe primero el café a las 8 y el burrito a la 1; en la
tarde R23 no aplica. Es razonamiento **no monótono** con un hecho que cambia con el tiempo. Los
promedios de la evaluación no cambian (R23 reordena, no agrega); `evaluar --hora` permite
repetirla a una hora fija. 129 pruebas en total.

## 24. El carrito como hecho volátil: R24 y R25 (26-nov-2026)

Segundo hecho volátil que pide el contexto maestro ("faltan los volátiles: sesión, carrito…").

- El carrito vive en el navegador (`sessionStorage`). Cada vez que cambia, `campusgo.js` manda
  **solo los ids** a `POST /carrito/sincronizar/`, que los guarda en la **sesión**, no en la
  base: es un hecho del momento, no historial. Al comprar se vacía.
- Hecho `en_carrito(U, P)` en la memoria de trabajo (catálogo, *Para ti*, "¿por qué no?" y la
  sugerencia de la IA, cuya caché ahora depende del carrito).
- **R24** (P3, causal): `impulsa(U, Q, 'R24', P) :- en_carrito(U, P), comprados_juntos(P, Q), Q \= P.`
  "Va con P, que tienes en tu carrito".
- **R25** (P5, veto): lo que ya está en el carrito no se recomienda ("Ya está en tu carrito").
- Probado en la página: con "Bases de datos" en el carrito, *Para ti* recomienda "Redes de
  computadoras" por R24 y el paso "Hechos" muestra "lo que tienes en el carrito (1)".
- **Corrección encontrada en la prueba:** el número de versión de los archivos estáticos
  (`?v=…`) solo cambiaba con el CSS, así que el navegador seguía usando un `campusgo.js` viejo
  después de un despliegue. Ahora cambia con el CSS o con el JS, y el catálogo revisa que la
  función exista antes de llamarla, para que el carrito nunca se rompa. 135 pruebas en total.

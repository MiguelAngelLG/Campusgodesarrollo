# Entregables de la materia — Inteligencia Artificial (ISC)

Trabajos entregados por el **Equipo 2 — Los Zonicos** para la materia de Inteligencia Artificial
(Instituto Tecnológico de Tijuana, grupo SB, periodo Agosto–Diciembre 2026, Dr. Arnulfo Alanis Garza).

En conjunto describen **hacia dónde va el proyecto**: convertir Campus Go en un marketplace con un
**sistema de recomendación de productos basado en IA**.

| # | Documento | Fecha | Qué contiene |
|---|---|---|---|
| 01 | [Líder y organización del equipo](01_Lider-y-organizacion-del-equipo.pdf) | 14/09/2026 | Integrantes, roles, correos y el enfoque tras la retroalimentación del profesor. |
| 02 | [Anteproyecto](02_Anteproyecto.pdf) | 14/09/2026 | **Lo planteado**: problema, objetivos, hipótesis, estado del arte, metodología de 8 etapas, plan de trabajo y cronograma. |
| 03 | [Base de conocimiento, mapa conceptual y red semántica](03_Base-de-conocimiento_mapa-conceptual_red-semantica.pdf) | 29/09/2026 | Documento base del proyecto para usar con un asistente de IA, estado de las etapas, mapa conceptual y red semántica. |
| 04 | [Examen U1–U2 (artículo, formato Springer)](04_Examen-U1-U2_articulo-formato-Springer.pdf) | Unidades 1–2 | **Punto actual documentado**: diseño preliminar del sistema experto (hechos, reglas, motor de inferencia), arquitectura, mapa conceptual y red semántica. |
| 05 | [Examen U1–U2 (presentación)](05_Examen-U1-U2_presentacion.pdf) | Unidades 1–2 | Presentación del examen: resultados del muestreo de datos, reglas R1–R5 y próximos pasos. |

## Resumen del proyecto

**Título:** Implementación de un sistema de recomendación inteligente para personalizar la experiencia de compra en Campus GO.

**Objetivo general:** desarrollar e integrar un sistema inteligente de recomendación de productos en Campus Go,
usando el historial y comportamiento de consumo de los usuarios para generar recomendaciones personalizadas.

**Flujo propuesto:**

```
Usuario → historial de compras → categorías → frecuencia → productos relacionados
        → perfil de consumo → recomendación → compra dentro de Campus Go
```

**Diseño del sistema experto (examen U1–U2):**

- **Hechos:** se obtienen de la base de datos (por ejemplo, "el usuario 21 ha realizado 7 compras" o "Cables Ethernet pertenece a tecnología").
- **Reglas (SI… ENTONCES):**
  - **R1:** recomendar productos activos de la categoría dominante del usuario.
  - **R2:** subir el peso de una categoría si el usuario compró 3 o más veces en ella.
  - **R3:** no recomendar productos sin inventario.
  - **R4:** excluir productos con nombres de prueba.
  - **R5:** ordenar por P(compra | categoría) con Bayes.
- **Motor de inferencia:** API de IA externa, heurística y búsqueda A*, y razonamiento probabilístico (Bayes) para historiales cortos.

**Fuera del alcance inicial (trabajo futuro):** predicción de demanda, recomendaciones de inventario,
minería de datos avanzada, Self Checkout, sensores y visión artificial.

## Estado de la metodología

Según el último documento (examen U1–U2). Los avances posteriores y el estado actualizado
están en la [bitácora de avances](BITACORA.md).

| Etapa | Estado |
|---|---|
| 1. Preparación de la plataforma (GitHub) | ✅ Realizada |
| 2. Análisis de la base de datos | ✅ Realizada |
| 3. Selección y preparación de datos (muestreo) | ✅ Realizada |
| 4. Pruebas con la API de IA | 🔄 En curso |
| 5. Definición del perfil de consumo | ⏳ Pendiente |
| 6. Desarrollo del recomendador | ⏳ Pendiente |
| 7. Integración con Campus Go (views y paneles) | ⏳ Pendiente |
| 8. Pruebas y evaluación | ⏳ Pendiente |

**Fechas de avance:** Avance 2: 5 de noviembre · Avance 3: 26 de noviembre · después, entrega final.

## Observaciones del muestreo que afectan al código

La presentación del examen (documento 05) señala problemas en los datos reales que el recomendador debe considerar:

- **Productos con nombres de prueba** ("ewrwr", "21332"...): hay que filtrarlos (regla R4).
- **Checkouts repetidos:** las compras 7, 8 y 9 son el mismo pedido enviado varias veces. El botón de
  confirmar compra ahora se desactiva mientras se procesa, lo que evita nuevos duplicados desde la página.
- **Cuentas de demostración:** "Test Django", "Cliente Test" y "Vendedor Test" no son usuarios reales.
- **El perfil se basa en `compra_realizada`:** la categoría se guarda al momento de comprar, así que el historial se conserva aunque el producto cambie o se desactive.

# Mapa mental, mapa conceptual y red semántica

Segundo a cuarto eslabón de la cadena:

```
lluvia de ideas → mapa mental → mapa conceptual → red semántica → autómata → reglas
```

Los diagramas están en Mermaid: GitHub los dibuja solos. Para el PPT, se exportan con
[mermaid.live](https://mermaid.live) pegando el bloque de código.

---

## 1. Mapa mental: ¿de qué va el proyecto?

**Pertenencia, sin verbos.** Un núcleo y ocho ramas que agrupan los temas de la
[lluvia de ideas](lluvia_de_ideas.csv). Todavía no hay causa ni efecto.

```mermaid
mindmap
  root((Campus Go<br/>recomendador))
    Estudiante
      Comprador
      Vendedor
      Perfil de consumo
      Favoritos
    Producto
      Categoría
      Precio
      Inventario
      Estado
    Compra
      Pedido
      Historial
      Carrito
      Checkout
    Datos
      Hechos persistentes
      Hechos volátiles
      Limpieza
      Muestreo
    Sistema experto
      Base de conocimiento
      Motor de inferencia
      Explicación
      Vetos
    Incertidumbre
      Historial corto
      Bayes
      Arranque en frío
    IA generativa
      Claude
      Redacción
      Gobernada por reglas
    Campus
      Entrega en persona
      Comunidad
      Ciclos de consumo
```

---

## 2. Mapa conceptual: ¿qué causa qué?

**Los mismos conceptos, ahora atados con verbos.** El mapa mental solo agrupa. Este mapa dice
qué causa qué, y por eso es el que se puede programar: cada flecha con verbo es candidata a regla.

```mermaid
flowchart LR
    EST[Estudiante] -->|realiza| COM[Compra]
    EST -->|marca| FAV[Favorito]
    EST -->|publica| PRO[Producto]
    COM -->|se registra en| HIS[Historial]
    COM -->|descuenta| INV[Inventario]
    HIS -->|se limpia en| HEC[Hechos]
    FAV -->|aporta| HEC
    PRO -->|aporta| HEC
    HEC -->|llenan| MEM[Memoria de trabajo]
    HIS -->|define| PER[Perfil de consumo]
    PER -->|pondera| CAT[Categoría]
    MEM -->|activa| REG[Reglas]
    PER -->|activa| REG
    REG -->|se aplican con| MOT[Motor de inferencia]
    MOT -->|recorre| ARB[Árbol de búsqueda]
    MOT -->|produce| REC[Recomendación]
    VET[Regla de veto] -->|bloquea| REC
    INV -->|dispara| VET
    BAY[Bayes] -->|ordena| REC
    IA[IA generativa] -->|propone y redacta| REC
    VET -->|gobierna a| IA
    MOT -->|deja| TRA[Traza]
    TRA -->|construye| EXP[Explicación]
    EXP -->|justifica| REC
    REC -->|se muestra al| EST
    REC -->|genera| COM
```

Lectura en voz alta, de arriba a abajo:

- El estudiante **realiza** compras que **se registran** en el historial. El historial **se limpia**
  en hechos y **define** el perfil de consumo.
- Los hechos **llenan** la memoria de trabajo, que **activa** las reglas.
- El motor **recorre** el árbol de búsqueda y **produce** la recomendación. Los vetos **bloquean**
  lo que no se puede prometer y **gobiernan** a la IA.
- La traza del motor **construye** la explicación, que **justifica** la recomendación.
- La recomendación **genera** nuevas compras, y el ciclo se repite.

---

## 3. Red semántica / ontología: marcos y ranuras

Cada concepto es un **marco** (Minsky) con **ranuras**. Los hechos llenan las ranuras; las
reglas leen esas ranuras. Las ranuras marcadas con *derivada* las calcula el sistema (no están en
la base de datos).

### 3.1 Marcos

**Estudiante** (tabla `usuarios`)

| Ranura | Tipo | Fuente | Persistente / volátil |
|---|---|---|---|
| id | entero | `usuarios.id` | persistente |
| rol | comprador · vendedor · admin | `usuarios.rol` | persistente |
| es_demo | sí/no | *derivada*: comparte hash o se llama "test" | persistente |
| perfil | → Perfil de consumo | *derivada* | persistente (se recalcula) |
| favoritos | lista → Producto | `favoritos` | persistente |
| carrito | lista → Producto | `carrito` | **volátil** |
| producto_viendo | → Producto | sesión | **volátil** |

**Producto** (tabla `productos`)

| Ranura | Tipo | Fuente | Persistente / volátil |
|---|---|---|---|
| id, nombre, precio | — | `productos` | persistente |
| categoria | → Categoría | `productos.categoria` | persistente |
| vendedor | → Estudiante | `productos.vendedor_id` | persistente |
| inventario | entero ≥ 0 | `productos.inventario` | persistente (cambia con cada venta) |
| estado | disponible · agotado · pausado | `productos.estado` | persistente |
| activo | sí/no | `productos.activo` | persistente |
| es_prueba | sí/no | *derivada*: regla R18 | persistente |
| es_nuevo | sí/no | *derivada*: `creado_en` reciente | volátil (depende de la fecha) |

**Compra** (tabla `compra_realizada`)

| Ranura | Tipo | Fuente |
|---|---|---|
| comprador, vendedor | → Estudiante | `comprador_id`, `vendedor_id` |
| producto (nombre), categoria | texto, → Categoría | se copian **al momento de comprar** |
| cantidad, importe, fecha | — | `cantidad`, `precio_pagado`, `fecha` |
| pedido | → Pedido | *derivada*: mismas compras con igual comprador y fecha |
| es_valida | sí/no | *derivada*: reglas R01 (autocompra) y R02 (duplicado) |

**Perfil de consumo** (*derivado*, `perfil.py`)

| Ranura | Tipo |
|---|---|
| total_compras, gasto_total, ticket_promedio | número |
| pesos | Categoría → peso (suman 1) |
| dominante | → Categoría (R04) |
| frecuentes | lista → Categoría (R03) |
| recurrentes | lista → Producto (R08) |
| tipo_historial | sin compras · corto · suficiente (R05, R06) |

**Recomendación** (*derivada*, salida del motor)

| Ranura | Tipo |
|---|---|
| estudiante | → Estudiante |
| producto | → Producto |
| puntaje | número (Bayes, R16) |
| reglas_disparadas | lista → Regla |
| explicación | texto en segunda persona |
| origen | experto · IA (gobernada por R20) |

**Regla** (base de conocimiento)

| Ranura | Tipo |
|---|---|
| id | R01–R20 |
| prioridad | P1–P5 |
| tipo | diagnóstico · causal · veto |
| cuando / entonces | condición y acción |
| origen | examen U1–U2, muestreo, mecanismo de plataforma… |
| explicación | frase en segunda persona |

### 3.2 Taxonomía (3 niveles)

```
Usuario ─┬─ Comprador
         ├─ Vendedor
         └─ Administrador

Categoría ─┬─ Tecnología ──── Producto ──── (oferta de un vendedor)
           ├─ Libros
           ├─ Comida
           ├─ Ropa
           ├─ Servicios
           └─ Otros
```

En Campus Go cada publicación es a la vez producto y oferta: no hay un catálogo compartido entre
vendedores. El tercer nivel queda listo por si después se agrupan publicaciones del mismo producto.

### 3.3 Red semántica (relaciones entre marcos)

```mermaid
flowchart TB
    U[Usuario] -->|es-un| C[Comprador]
    U -->|es-un| V[Vendedor]
    C -->|tiene| PF[Perfil de consumo]
    C -->|realiza| CO[Compra]
    C -->|marca| FA[Favorito]
    V -->|publica| P[Producto]
    CO -->|de| P
    CO -->|pertenece-a| PE[Pedido]
    FA -->|de| P
    P -->|pertenece-a| CA[Categoría]
    PF -->|pondera| CA
    PF -->|tiene-dominante| CA
    R[Recomendación] -->|para| C
    R -->|sugiere| P
    R -->|justificada-por| RE[Regla]
    RE -->|lee| PF
    RE -->|lee| P
```

En forma de hechos (estilo Prolog, como en el ejemplo de la familia Simpson):

```prolog
es_un(comprador, usuario).          compro(usuario_21, cables_ethernet).
es_un(vendedor, usuario).           categoria(cables_ethernet, tecnologia).
publica(usuario_10, cables_ethernet).
favorito(usuario_21, rtx_6090).     inventario(rtx_6090, 1).

% "Un estudiante es frecuente de C si compró en C al menos 3 veces"  (R03)
frecuente(U, C) :- findall(P, (compro(U, P), categoria(P, C)), L), length(L, N), N >= 3.
```

# Autómatas

Avance 2 pide *"contemplando que ya se cuenta con la red semántica y autómata, presentar la V01"*.
Aquí van dos autómatas:

1. **Del dominio:** los estados por los que pasa un estudiante en Campus Go y los eventos que
   generan hechos para el sistema experto.
2. **Del motor de inferencia:** los estados por los que pasa una consulta de recomendación,
   incluido el **backtracking**, con un ejemplo real del árbol de búsqueda.

Los diagramas están en Mermaid (GitHub los dibuja; para el PPT se exportan con [mermaid.live](https://mermaid.live)).

---

## 1. Autómata del dominio: el estudiante en Campus Go

```mermaid
stateDiagram-v2
    [*] --> Visitante
    Visitante --> SesionIniciada: iniciar sesión / registrarse
    SesionIniciada --> Navegando: abrir catálogo
    Navegando --> ViendoProducto: elegir producto
    ViendoProducto --> Navegando: volver
    ViendoProducto --> Navegando: marcar favorito · hecho favorito
    Navegando --> ConCarrito: agregar al carrito · hecho volátil carrito
    ViendoProducto --> ConCarrito: agregar al carrito
    ConCarrito --> Navegando: seguir comprando
    ConCarrito --> Checkout: confirmar compra
    Checkout --> ConCarrito: cancelar / sin inventario
    Checkout --> CompraRegistrada: pago confirmado · hecho compra
    CompraRegistrada --> PerfilActualizado: recalcular perfil
    PerfilActualizado --> Recomendando: consultar al motor
    SesionIniciada --> Recomendando: abrir "Recomendado para ti"
    Recomendando --> Navegando: mostrar recomendaciones con su porqué
    Navegando --> Visitante: cerrar sesión
```

| Estado | Qué significa | Hechos que produce |
|---|---|---|
| Visitante | Sin sesión: no hay perfil | — |
| SesionIniciada | Se conoce al estudiante y su rol | `rol`, `es_demo` |
| Navegando | Ve el catálogo con filtros | — |
| ViendoProducto | Mira un producto concreto | `producto_viendo` (volátil) |
| ConCarrito | Tiene productos sin comprar | `carrito` (volátil) |
| Checkout | Confirma; el botón se desactiva para evitar duplicados | — |
| CompraRegistrada | La compra queda en `compra_realizada` y baja el inventario | `compro`, `inventario` |
| PerfilActualizado | Se recalculan pesos, dominante y frecuentes | `perfil` (R03, R04) |
| Recomendando | El motor infiere y explica | `recomendación`, `traza` |

**Transiciones que alimentan al experto:**
- marcar favorito → regla R07;
- comprar → R01–R04 y R08;
- un carrito sin comprar es un hecho volátil, que queda para una iteración posterior.

**Ciclo de retroalimentación:** CompraRegistrada → PerfilActualizado → Recomendando → Navegando →
CompraRegistrada. Cada compra cambia los hechos, y con ellos las conclusiones, **sin cambiar las
reglas**.

---

## 2. Autómata del motor de inferencia

```mermaid
stateDiagram-v2
    [*] --> RecibirConsulta: recomendable(U, P)?
    RecibirConsulta --> CargarHechos
    CargarHechos --> Diagnosticar: memoria de trabajo lista
    Diagnosticar --> ArranqueEnFrio: R05 sin compras
    Diagnosticar --> ElegirMeta: R03 R04 R06 R07 R08
    ArranqueEnFrio --> ElegirMeta: meta = populares (R15)
    ElegirMeta --> ProbarCandidato: siguiente candidato
    ProbarCandidato --> EvaluarVetos: una regla de impulso unifica (R10 R12 R13 R14 R15)
    ProbarCandidato --> Retroceder: ninguna regla unifica
    EvaluarVetos --> Aceptar: pasa R17 R18 R19
    EvaluarVetos --> Retroceder: un veto falla
    Aceptar --> ProbarCandidato: guardar en la agenda con su traza
    Retroceder --> ProbarCandidato: deshacer ligaduras y probar el siguiente
    ProbarCandidato --> Ordenar: sin más candidatos
    Ordenar --> Explicar: R16 Bayes; R20 si hubo IA
    Explicar --> [*]: recomendaciones + porqué
```

El estado **Retroceder** es el **backtracking**: cuando una condición falla, el motor deshace lo
que había ligado (el candidato P) y prueba la siguiente opción, igual que Prolog al buscar
`hermano(bart, Y)`.

### 2.1 Árbol de búsqueda con datos reales

Consulta: **`recomendable(usuario_13, P)`**. Usuario_13 compró 2 productos de tecnología, así que
su categoría dominante es tecnología (R04) y su historial es corto (R06). Datos del 29-oct-2026.

```mermaid
flowchart TB
    Q["recomendable(usuario_13, P)"] --> D["R04: dominante = tecnologia<br/>R06: historial corto"]
    D --> R10["R10: categoria(P, tecnologia), activo(P)"]
    R10 --> P14["P = 14 RTX 6090"]
    R10 --> P15["P = 15 Cables Ethernet"]
    R10 --> P32["P = 32 '21332'"]
    R10 --> P44["P = 44 '12321321'"]
    R10 --> P45["P = 45 'hvjhvvhjjkjb'"]
    P14 --> V14["R17 inventario 1 ✔ · R18 ✔ · R19 ✔"] --> OK14["✅ éxito"]
    P15 --> V15["R17 inventario 2 ✔ · R18 ✔ · R19 ✔"] --> OK15["✅ éxito"]
    P32 --> V32["R17 ✔ · R18 nombre de prueba ✘"] --> F32["❌ falla → retrocede"]
    P44 --> V44["R17 ✔ · R18 nombre de prueba ✘"] --> F44["❌ falla → retrocede"]
    P45 --> V45["R17 ✔ · R18 nombre de prueba ✘"] --> F45["❌ falla → retrocede"]
    OK14 --> ORD["R16: ordenar por P(compra | tecnologia)"]
    OK15 --> ORD
```

Orden real de la búsqueda:
1. P=14 tiene éxito y se guarda.
2. P=15 tiene éxito.
3. P=32 falla en R18, se deshace la ligadura y se retrocede.
4. P=44 y P=45 fallan en R18 de la misma forma.
5. Ya no hay más candidatos de tecnología: se ordena y se explica.

Explicación que vería el estudiante (traza → texto):

> *Te recomendamos **Cables Ethernet** porque la mayoría de tus compras son de tecnología (R10) y
> todavía tiene existencias (R17).*

Lo que **no** se recomienda, y por qué (la pregunta "¿por qué no Y?" de MYCIN):

> *"21332" no aparece porque su nombre parece de prueba (R18).*

---

## 3. Relación con el material del curso

| Concepto del curso (Prolog) | En Campus Go |
|---|---|
| Hechos `progenitor(homer, bart).` | Filas de la BD convertidas en hechos (`compro`, `categoria`, `inventario`) |
| Regla `hermano(X,Y) :- progenitor(P,X), progenitor(P,Y), X \= Y.` | Reglas R01–R20 con condición y acción ([REGLAS.md](REGLAS.md)) |
| Unificación: ligar `P = homer` | Ligar el candidato `P = 15` |
| Backtracking: deshacer al fallar y probar la siguiente cláusula | Estado *Retroceder* del autómata 2 |
| Árbol de `?- hermano(bart, Y).` | Árbol de `recomendable(usuario_13, P)` |
| Duplicados y `setof/3` | Un producto que llega por dos reglas aparece una vez, con ambas razones |

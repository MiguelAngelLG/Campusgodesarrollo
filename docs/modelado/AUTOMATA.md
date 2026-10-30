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
su categoría dominante es tecnología (R04) y su historial es corto (R06). Es la salida real del
motor V01 (`python manage.py inferir 13 --arbol`) con los datos del 29-oct-2026.

R10 recorre **todos** los productos de tecnología del catálogo (11 en total), y los vetos se
prueban en orden: primero R17, luego R18, luego R19.

```mermaid
flowchart TB
    Q["recomendable(13, P)"] --> D["R04: dominante(13, tecnologia)<br/>R06: historial corto"]
    D --> R10["R10: categoria(P, tecnologia)"]
    R10 --> P11["P = 11 'ewrwr'"] --> F11["R17 inactivo ✘ → retrocede"]
    R10 --> P13["P = 13 GTA VI"] --> F13["R17 inactivo ✘ → retrocede"]
    R10 --> P14["P = 14 RTX 6090"] --> OK14["R17 ✔ R18 ✔ R19 ✔ → ✅ éxito"]
    R10 --> P15["P = 15 Cables Ethernet"] --> OK15["R17 ✔ R18 ✔ R19 ✔ → ✅ éxito"]
    R10 --> P28["P = 28, 29, 33, 40<br/>sin existencias"] --> F28["R17 ✘ → retrocede"]
    R10 --> P32["P = 32, 44, 45<br/>'21332', '12321321', 'hvjhvvhjjkjb'"] --> F32["R17 ✔ · R18 nombre de prueba ✘ → retrocede"]
    OK14 --> ORD["R16: ordenar por P(compra | tecnologia) = 0.38"]
    OK15 --> ORD
```

Orden real de la búsqueda:
1. P=11 falla en R17 (inactivo); el motor deshace la ligadura y retrocede.
2. P=13 falla igual.
3. P=14 y P=15 pasan los tres vetos: **éxito**.
4. P=28, 29, 33 y 40 fallan en R17 (sin existencias o inactivos).
5. P=32, 44 y 45 pasan R17 pero fallan en R18.
6. Ya no hay más productos de tecnología: se ordena (R16) y se explica.

Resultado: **1.** Cables Ethernet, **2.** RTX 6090. La misma probabilidad (0.38) se desempata por
popularidad en el campus.

Fragmento de la traza real (modelo de 4 puertos de Prolog):

```
→ recomendable(13, P, R, D)
  → impulsa(13, P, R, D)
    ⇒ R10 · impulsa(13, P, R10, C)
    ✔ dominante(13, tecnologia)
    ✔ categoria(11, tecnologia)
  → no(vetado(13, 11, _))
    ✔ vetado(13, 11, R17)
  ✘ no(vetado(13, 11, _))        ← falla: retrocede
  ↺ impulsa(13, P, R, D)          ← REDO: siguiente producto
    ✔ categoria(14, tecnologia)
  → no(vetado(13, 14, _))
    ✘ vetado(13, 14, _)
  ✔ no(vetado(13, 14, _))
✔ recomendable(13, 14, R10, tecnologia)
```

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

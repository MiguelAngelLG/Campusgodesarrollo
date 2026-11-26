# Búsqueda heurística A* sobre la red semántica

Punto 4 de la tarea guía ("añadir heurísticas y búsqueda: A*, búsqueda local") y requisito
"Heurística / búsqueda aplicada a algún problema del dominio" de la checklist del profesor.

Código: `pweb/recomendador/busqueda.py` · Comando: `manage.py astar` · Página: *Para ti* ·
Pruebas: `pweb/recomendador/tests_busqueda.py`

## El problema

> Desde el estudiante, ¿cuáles son los productos **más cercanos** en la red semántica?

La red semántica ([MAPAS.md §3](../modelado/MAPAS.md)) une al estudiante con categorías, favoritos
y productos que se compran juntos. A* busca las rutas de **menor costo** que terminan en un
producto que el sistema experto **no veta**. Es una segunda forma de razonar, distinta del motor
de reglas, y sirve para compararlos.

## El grafo

| Arista | Costo | De dónde sale |
|---|---|---|
| Tú → categoría C | 1 − P(compra \| C) | Bayes con Laplace (R16): mientras más compras en C, más cerca |
| Tú → producto favorito | 0.2 | Interés explícito (R07) |
| Categoría C → producto P | 1 − 0.5 × popularidad(P) / popularidad máxima | Lo más comprado del campus está más cerca |
| Producto P → producto Q | 0.4 | Comprados juntos en un pedido (R13) |

- **Meta:** un producto **aprobado por el motor** (sin R17, R18, R19 ni R21).
- Los productos vetados **se pueden atravesar** pero no son meta. Por ejemplo, un favorito
  agotado lleva a su complemento "comprado junto".

## La heurística y por qué es correcta

```
h(producto)    = 0
h(categoría C) = costo mínimo de C a cualquiera de sus productos
h(Tú)          = 0
f(n) = g(n) + h(n)    g = costo recorrido desde Tú
```

- **Admisible:** nunca sobreestima. Desde una categoría siempre hay que cruzar al menos una
  arista categoría → producto, y h es la más barata de ellas.
- **Consistente:** h(n) ≤ costo(n, m) + h(m) en cada arista. Por eso A* saca las metas de la
  frontera **en orden de costo real**: la primera es la ruta óptima, la segunda la siguiente, etc.
- Las pruebas automáticas lo **verifican con Dijkstra**: calculan el costo real a la meta más
  cercana desde cada nodo y comprueban que h nunca lo supera, en un grafo de ejemplo y en el grafo
  construido desde la base de datos.

## Ejemplo real: Usuario_13 (29-oct-2026)

`python manage.py astar 13 --traza`

```
  #  Nodo                       g      h      f = g + h
  1. Tú                         0.000  0.000  0.000
  2. Libro De Contabilidad      0.200  0.000  0.200   (favorito, inactivo: se atraviesa)
  3. Cargadores Para Iphone     0.200  0.000  0.200   (favorito, inactivo)
  4. Hamburguesas               0.600  0.000  0.600   ← meta 1 (comprado junto con el libro)
  5. Laptop HP 240 G9 14"       0.600  0.000  0.600   (comprado junto con los cargadores; inactivo)
  6. 💻 Tecnología              0.625  0.500  1.125
  7. Cables Ethernet            1.125  0.000  1.125   ← meta 2
  8. 🔧 Servicios               0.875  0.500  1.375
  9. lulu                       1.375  0.000  1.375   ← meta 3
 ...
 16. RTX 6090                   1.625  0.000  1.625   ← meta 5
```

| # | Ruta | Costo |
|---|---|---|
| 1 | Tú → Libro De Contabilidad → **Hamburguesas** | 0.600 |
| 2 | Tú → Tecnología → **Cables Ethernet** | 1.125 |
| 3 | Tú → Servicios → **lulu** | 1.375 |
| 4 | Tú → Servicios → **Bocchichona** | 1.542 |
| 5 | Tú → Tecnología → **RTX 6090** | 1.625 |

**Nodos expandidos: 16 de 40.** La heurística evita abrir categorías y productos que no pueden
mejorar las rutas encontradas.

**Comparación con el motor de reglas** (caso 1 de [MOTOR.md](MOTOR.md)): el motor recomienda
Cables Ethernet y RTX 6090, ambos por R10. A* encuentra esos dos y además descubre **Hamburguesas**,
siguiendo una cadena favorito → comprado junto que ninguna regla individual recorre. Los dos
métodos se complementan: las reglas explican, la búsqueda explora.

## Dónde se ve

- **Página *Para ti*:** tarjeta "Rutas más cortas en la red semántica (A*)" con las 5 rutas y un
  desplegable con la tabla de expansiones (g, h, f y tamaño de la frontera).
- **Comando:** `python manage.py astar <usuario> [--traza] [-k N]`.

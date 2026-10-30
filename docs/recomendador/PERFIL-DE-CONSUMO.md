# Fase 2 — Perfil de consumo

Etapa 5 de la metodología. El perfil resume **qué le interesa a cada usuario** según su
historial limpio (ver [HECHOS-Y-LIMPIEZA.md](HECHOS-Y-LIMPIEZA.md)). Es la entrada del motor
de inferencia de la fase 4.

Código: `pweb/recomendador/perfil.py` · Comando: `manage.py perfil` · Página: **Mi perfil**

## Qué contiene

| Dato | Cálculo |
|---|---|
| Compras, gasto total, ticket promedio | Sobre las compras limpias |
| Por categoría: compras, unidades y gasto | Agrupando el historial por la categoría guardada al comprar |
| **Peso** de cada categoría | Proporción de compras en esa categoría, con la regla R2 aplicada y normalizado para que sumen 1 |
| Categoría dominante | La de mayor peso. En empate, aquella en la que gastó más |
| Productos más comprados | Los 5 nombres que más se repiten |

### ¿Por qué el peso usa el número de compras?

El peso cuenta **compras**, no unidades ni dinero:

- **Unidades:** una compra de 8 cargadores dominaría el perfil aunque sea un solo pedido.
- **Dinero:** un producto caro (una laptop de $5,000) pesaría más que varias compras baratas,
  aunque el interés repetido es lo que mejor indica una preferencia.

El gasto se conserva en el perfil para mostrarlo y como desempate.

## Regla R2

> **SI** la frecuencia de compra en una categoría es ≥ 3 **ENTONCES** aumentar el peso de esa categoría.

Implementación: el peso base de esa categoría se multiplica por **1.5** (`FACTOR_R2`) antes de
normalizar. Ambos valores (`UMBRAL_FRECUENTE = 3`, `FACTOR_R2 = 1.5`) están al inicio de
`perfil.py` para ajustarlos.

Ejemplo: 3 compras de tecnología y 1 de comida.

| Categoría | Compras | Peso base | Con R2 | Peso final |
|---|---|---|---|---|
| tecnología | 3 | 3 | 4.5 | 4.5 / 5.5 = **0.82** |
| comida | 1 | 1 | 1 | 1 / 5.5 = **0.18** |

Sin R2 los pesos serían 0.75 y 0.25: la regla refuerza la preferencia confirmada.

## Resultados con los datos reales (29/10/2026)

```
python manage.py perfil
```

| Usuario | Compras | Gasto | Dominante | Categorías (peso) |
|---|---|---|---|---|
| Usuario_1 | 1 | $300.00 | tecnología | tecnología 1.00 |
| Usuario_5 | 1 | $350.00 | ropa | ropa 1.00 |
| Usuario_13 | 2 | $8,600.00 | tecnología | tecnología 1.00 |
| Usuario_20 | 2 | $700.00 | servicios | servicios 1.00 |
| **Usuario_21** | **11** | **$8,010.00** | **servicios** | servicios 0.32 (R2), tecnología 0.32 (R2), comida 0.14, ropa 0.07, otros 0.07, libros 0.07 |
| Usuario_25 | 1 | $2,000.00 | ropa | ropa 1.00 |
| Usuario_26 | 1 | $5.00 | servicios | servicios 1.00 |

Observaciones:

- **Usuario_21** es el único perfil variado y el único donde se activa R2 (en dos categorías).
  Sus 4 compras de "Cables Ethernet" cuentan como 3, porque una era un checkout repetido.
  Servicios y tecnología empatan en peso; gana servicios porque gastó más ($4,010 contra $750).
- Los otros 6 usuarios tienen **una sola categoría**: su perfil es correcto pero da poca información.
  Para ellos el motor tendrá que apoyarse en la popularidad general y en Bayes (fase 4).
- Usuario_13 tiene 2 compras pero 9 unidades (8 cargadores). Con el peso por compras, esos
  cargadores no inflan el perfil.

## Dónde se ve

En **Mi perfil**, sección **Tu perfil de consumo**:

- resumen (compras, gasto, ticket promedio y categoría principal);
- una barra por categoría con su porcentaje, marcada como **Frecuente** cuando aplica R2;
- los productos que más compra.

Si el usuario no tiene compras, se muestra un mensaje explicando que el perfil aparecerá cuando compre.

## Uso desde el código

```python
from recomendador.perfil import perfil_de_consumo

perfil = perfil_de_consumo(usuario_id)
perfil.dominante.categoria          # 'servicios'
[(c.categoria, c.peso, c.frecuente) for c in perfil.categorias]
```

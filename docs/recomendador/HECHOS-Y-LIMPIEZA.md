# Fase 1 — Hechos y limpieza de datos

Primera pieza del sistema experto: obtener los **hechos** (el historial de compras de cada
usuario y los productos que se pueden recomendar) a partir de la base de datos, limpiando el
ruido que encontró el muestreo del examen U1–U2 (etapas 3 y 4 de la metodología).

Código: `pweb/recomendador/hechos.py` · Comando: `manage.py muestreo` · Pruebas: `pweb/recomendador/tests.py`

## Principio: limpiar al leer, no borrar

La limpieza se aplica **cada vez que se leen los datos**. No se modifica ni se borra nada
en la base. Así:

- el historial original queda completo para auditarlo o cambiar los criterios después;
- los criterios están en un solo lugar del código y son fáciles de ajustar.

## Fuentes

| Hecho | Tabla | Notas |
|---|---|---|
| Historial de compras | `compra_realizada` | Guarda el nombre y la categoría **al momento de comprar**, aunque después el producto cambie o se desactive. `precio_pagado` es el total (ya incluye la cantidad). |
| Productos candidatos | `productos` | Solo los que se pueden recomendar hoy. |
| Cuentas de demostración | `usuarios` | Solo para marcarlas; no se exportan nombres ni correos. |

## Criterios de limpieza del historial

Cada compra se revisa en este orden y se descarta con el **primer** motivo que cumpla:

| Motivo | Criterio | Por qué |
|---|---|---|
| Autocompra | `comprador_id = vendedor_id` | Alguien comprando su propio producto para probar la página. No refleja interés real. *(Hallazgo nuevo: no estaba en el examen.)* |
| Nombre de prueba (R4) | Ver la regla siguiente | "ewrwr", "21332"… no son productos reales. |
| Cuenta de demostración | Solo con `--sin-demo` | Ver la sección siguiente. |
| Checkout repetido | Mismo comprador, nombre, cantidad e importe con **60 segundos o menos** respecto a la compra igual anterior | Un mismo pedido enviado varias veces (compras 7, 8 y 9). |

### Regla R4: ¿cuándo un nombre es de prueba?

1. Está en la lista `NOMBRES_PRUEBA` (casos que la heurística no detecta, como "leshe shabo").
2. No tiene ninguna letra ("21332", "12321321").
3. Todas sus palabras de 4 letras o más parecen **tecleo al azar**: no tienen vocales, tienen
   5 o más consonantes seguidas, o tienen muy pocas vocales (20 % o menos) **y** 4 consonantes
   seguidas ("ewrwr", "hvjhvvhjjkjb").

Se probó contra todos los nombres reales del catálogo para que no marque productos válidos
("RTX 6090", "Grand Theft Auto VI", "Calculadora científica Casio fx881ex"…). Es una
heurística: si aparece un caso nuevo, se agrega a `NOMBRES_PRUEBA`.

### Cuentas de demostración

Se detectan dos señales: **comparten el hash de contraseña** con otra cuenta (fueron copiadas,
no registradas) o su nombre contiene la palabra "test". En los datos reales son
Usuario_20 ("Test Django"), Usuario_21 ("Cliente Test") y Usuario_23 ("Vendedor Test").

**Por defecto sus compras se incluyen.** Sin ellas solo quedan 6 compras limpias, muy pocas
para construir perfiles. Además, Usuario_21 es el ejemplo que usa el examen (7 compras en varias
categorías) y su comportamiento es una simulación razonable de un comprador. Para análisis
estrictos existe `--sin-demo`.

## Productos candidatos (R3 y R4)

Un producto se puede recomendar si `activo = 1`, `estado = 'disponible'`, `inventario > 0` (R3)
y su nombre no es de prueba (R4).

## Resultados con los datos reales (29/10/2026)

```
python manage.py muestreo
```

| Concepto | Cantidad |
|---|---|
| Compras registradas | 31 |
| Descartadas por autocompra | 8 (ids 2, 3, 7, 8, 9, 18, 21, 24) |
| Descartadas por nombre de prueba | 3 (ids 10, 11, 22) |
| Descartadas por checkout repetido | 1 (id 15) |
| **Compras limpias** | **19** · $19,965.00 · 7 compradores |
| Compras limpias sin cuentas demo (`--sin-demo`) | 6 · $11,255.00 · 5 compradores |
| Productos candidatos | 16 de 19 activos con inventario |

Compras limpias por categoría:

| Categoría | Compras | Importe |
|---|---|---|
| tecnología | 6 | $9,650.00 |
| servicios | 6 | $4,715.00 |
| ropa | 3 | $4,350.00 |
| otros | 1 | $800.00 |
| libros | 1 | $340.00 |
| comida | 2 | $110.00 |

Las compras 7, 8 y 9 (el checkout repetido del examen) aparecen como **autocompra** porque ese
es el primer motivo que cumplen: el usuario 11 se compró su propio producto "21332".

**Conclusión para el proyecto:** con 19 compras de 7 compradores el historial es corto. Esto
confirma lo planteado en el examen: el motor necesita razonamiento probabilístico (Bayes con
suavizado) y una estrategia para usuarios sin compras.

## Uso del comando

```bash
cd pweb
python manage.py muestreo                                   # resumen en pantalla
python manage.py muestreo --salida muestreos/muestreo.json  # compras, descartes y candidatos
python manage.py muestreo --salida muestreos/compras.csv    # solo compras limpias (Excel)
python manage.py muestreo --sin-demo                        # sin cuentas de demostración
```

- Solo **lee** la base de datos.
- Los usuarios se exportan como `Usuario_<id>`, sin nombre ni correo.
- La carpeta `muestreos/` está en `.gitignore`: las exportaciones no se suben al repositorio.

## Uso desde el código (fases siguientes)

```python
from recomendador import hechos

hechos.historial(usuario_id)    # compras limpias de un usuario (perfil de consumo, fase 2)
hechos.productos_candidatos()   # productos que cumplen R3 y R4 (motor de inferencia, fase 4)
```

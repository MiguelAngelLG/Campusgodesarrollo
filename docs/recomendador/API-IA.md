# Fase 3 — Pruebas con la API de IA (Claude)

Etapa 4 de la metodología. El recomendador le manda a **Claude** el perfil de consumo (fase 2) y
los productos candidatos (fase 1), y Claude responde qué productos recomendar y por qué.

Código: `pweb/recomendador/ia.py` · Comando: `manage.py probar_ia` · Pruebas: `pweb/recomendador/tests_ia.py`

> **Estado (29/10/2026):** todo listo y probado **sin llave**. Se probó la solicitud con el SDK
> real contra una API falsa local. Falta crear la llave y cargar créditos para hacer las primeras
> pruebas reales.

## Cómo funciona

```
perfil de consumo + productos candidatos
        → solicitud a Claude (con reglas R1–R5 en las instrucciones)
        → respuesta en JSON con formato garantizado
        → validación en el código → recomendaciones con su razón
```

- **Formato garantizado.** Se usan *structured outputs*: la API obliga a que la respuesta
  cumpla un esquema JSON (`producto_id`, `razon`, `confianza` alta/media/baja y un resumen del perfil).
- **La IA no puede inventar productos.** El código descarta cualquier `producto_id` que no esté
  entre los candidatos, los repetidos y los que pasan del límite (5 por defecto). Los descartes
  se registran para medir qué tan seguido pasa.
- **Sin datos personales.** A Claude solo se le envían categorías, pesos, nombres de productos
  comprados y el catálogo candidato. Nunca nombres, correos ni ids de otros usuarios.
- **No se recomiendan los productos que vende el propio usuario.**
- **Respaldo automático.** Si el modelo rechaza una solicitud, el servidor de Anthropic la
  reintenta con otro modelo (`fallbacks: "default"`). Claude Haiku no tiene esta opción.
- **Errores claros.** Llave inválida, sin créditos, límite de solicitudes, sin conexión,
  respuesta cortada o rechazada: cada caso tiene su mensaje.
- **Sin llave, la IA queda desactivada.** El resto de la página funciona igual.

## Paso a paso para activarla (cuando tengas los créditos)

1. Entra a **https://platform.claude.com** y crea una cuenta (o inicia sesión).
2. **Billing → Add credits**: carga el monto (por ejemplo, $10 USD).
3. **Recomendado: Limits → Spend limit** (límite de gasto mensual). Pon un tope, por ejemplo
   $10, para que nunca se gaste más de lo cargado.
4. **API keys → Create key**: nómbrala `campusgo-raspberry` y **cópiala**. Solo se muestra una vez.
5. En la Raspberry, crea el archivo `.env` en la raíz del proyecto, con la llave. **Escribe la
   llave tú**; no la compartas por chat ni la subas a GitHub:

   ```bash
   cd ~/mi_proyecto_django
   cp .env.example .env
   nano .env            # pega la llave después de ANTHROPIC_API_KEY=
   chmod 600 .env       # solo tu usuario puede leerlo
   ```

6. Primera prueba real:

   ```bash
   cd ~/mi_proyecto_django/pweb
   ../venv/bin/python manage.py probar_ia 21
   ```

`.env` está en `.gitignore`: nunca se sube al repositorio, y los despliegues no lo tocan.
Si alguna vez la llave se filtra, bórrala en **API keys** y crea otra.

## Uso del comando

```bash
python manage.py probar_ia 21 --simular    # muestra qué se enviaría y cuánto costaría; no gasta
python manage.py probar_ia 21              # llamada real
python manage.py probar_ia 21 13 --cantidad 3
python manage.py probar_ia --todos         # todos los usuarios con compras
```

Cada llamada real se guarda en `pweb/muestreos/pruebas-ia/` (fuera del repo) con el modelo,
las recomendaciones, los descartes, los tokens y el costo estimado. Esos archivos son la
evidencia de las pruebas para el reporte de la etapa 4.

`--simular` funciona sin llave, así que cualquier integrante puede revisar la solicitud desde
Codespaces. **La llave solo debe estar en la Raspberry.**

## Modelo y costo

Se configuran en `.env` sin tocar el código:

| Variable | Valor por defecto | Opciones |
|---|---|---|
| `CAMPUSGO_IA_MODELO` | `claude-opus-5-5` | `claude-sonnet-5-5`, `claude-haiku-5-5` |
| `CAMPUSGO_IA_ESFUERZO` | `low` | `medium`, `high` (más razonamiento, más tokens) |

Precios por millón de tokens (entrada / salida) y costo aproximado por recomendación. Una
solicitud lleva unos 800–1,100 tokens de entrada con el catálogo actual:

| Modelo | Precio | Costo aprox. por usuario | Con $10 USD |
|---|---|---|---|
| Claude Opus 5.5 (por defecto) | $4 / $20 | ~$0.01–0.03 | ~300–1,000 pruebas |
| Claude Sonnet 5.5 | $2 / $10 | ~$0.005–0.015 | ~700–2,000 pruebas |
| Claude Haiku 5.5 | $0.10 / $0.50 | menos de $0.001 | decenas de miles |

El costo real depende de cuánto "piense" el modelo (tokens de salida). El comando muestra el
costo estimado de cada prueba con los tokens que reporta la API.

**Sugerencia para el reporte:** correr `--todos` con los tres modelos y comparar calidad
contra costo. Eso alimenta la evaluación de la fase 6.

## Siguiente paso (fases 4 y 5)

- **Fase 4:** el motor de reglas + Bayes genera recomendaciones **sin IA**. Sirven como respaldo
  cuando no hay llave o la API falla, y como punto de comparación.
- **Fase 5:** en la página, la IA solo redacta las explicaciones y sus resultados se guardan un
  tiempo (caché), para no pagar una llamada en cada visita.

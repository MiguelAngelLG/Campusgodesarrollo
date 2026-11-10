# Propuestas de diseño: azul y blanco, enfoque educativo

Cuatro direcciones para la imagen de Campus Go. Todas usan **azul y blanco**, inspiradas en el
estilo de los sistemas escolares del TecNM y en la forma de comprar de Mercado Libre, y todas
**ponen al frente al sistema experto** (reglas, "¿por qué?", vetos), que es lo que evalúa la materia.

> Son **prototipos**: se probaron inyectando CSS y un poco de HTML sobre la página real
> (`prototipos/`). Para implementarlos hay que pasar los colores a las variables de
> `campusgo.css` y mover el HTML extra a las plantillas. Usa la skill `campusgo-diseno`.

| # | Nombre | Idea |
|---|---|---|
| 1 | **Ámbar** | Barra superior azul marino, menú lateral blanco con el activo marcado, tarjetas blancas con sombra suave. Se siente como el portal escolar |
| 2 | **Mercado Campus** | Encabezado azul con buscador grande y menú horizontal (como Mercado Libre), fondo gris claro, precio grande, "Entrega gratis en el campus" en verde |
| 3 | **Aula** | Menú azul rey, banner "Modo aprendizaje" que explica hechos → reglas → vetos → Bayes, y el "¿Por qué?" abierto con la regla que se disparó |
| 4 | **Laboratorio** | Blanco con cuadrícula de libreta azul, los 4 pasos del experto numerados encima de las recomendaciones, IDs de reglas en letra de código |

## Recomendación

Combinar **1 + 3**: la estructura institucional de *Ámbar* para toda la tienda y los elementos
educativos de *Aula* (banner, "Conclusión del experto", "¿Por qué?" abierto) en "Recomendado para
ti" y en *Para ti*. Si el equipo prefiere que se sienta más tienda, usar *Mercado Campus* con los
4 pasos de *Laboratorio*.

## Paleta base

| Uso | Ámbar | Mercado Campus | Aula | Laboratorio |
|---|---|---|---|---|
| Primario | `#1b396a` | `#2968c8` / `#1f5fbf` | `#1554c0` / `#0f3d8c` | `#0a58ca` |
| Fondo | `#f4f6f9` | `#ededed` | `#f7faff` | `#ffffff` + cuadrícula `#eef3fc` |
| Superficie | `#ffffff` | `#ffffff` | `#ffffff` | `#ffffff` |
| Texto | `#1f2a3d` | `#333333` | `#14233f` | `#0d1b33` |
| Acento | dorado `#c99a2e` | verde envío `#00a650` | azul claro `#e7efff` | — |

## Pendientes antes de implementar

- Convertir a variables los ~15 colores fijos del tema oscuro (`rgba(0, 245, 196, …)`,
  `rgba(255, 255, 255, …)`, el degradado del menú lateral) en `campusgo.css` y en los `<style>`
  de `catalogo.html`, `perfil.html`, `registro.html` y `checkout.html`.
- Revisar el login (`auth_base.html`), que hoy es oscuro.
- Mostrar categorías con acento ("Tecnología").
- Probar escritorio (1366 px) y celular (390 px); en *Mercado Campus* el menú horizontal necesita su versión móvil.

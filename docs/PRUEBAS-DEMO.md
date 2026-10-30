# Copia de pruebas (demo) y recorrido de calidad

Para probar la página como un usuario real (iniciar sesión, comprar, publicar, editar el perfil)
**sin tocar los datos reales**, la Raspberry tiene una copia aparte de la base: `campusgo_demo`.

## Qué es la copia de pruebas

- Una **copia de la base real** con los usuarios **anonimizados**:
  - nombre "Estudiante 21";
  - correo `usuario21@demo.test`;
  - sin dirección ni foto.
- **Todas las cuentas** usan la misma contraseña de prueba, guardada solo en la Raspberry en
  `~/.campusgo_demo` (permisos 600; nunca se sube al repositorio).
- Las imágenes de productos se copian a `~/campusgo_demo_uploads`, para que lo que se suba en la
  copia no se mezcle con la página real.
- El servidor de la copia solo escucha **dentro de la Raspberry** (`127.0.0.1:8001`). Desde otra
  computadora se entra con un túnel SSH.

## Crearla (una sola vez)

Crear la base requiere `sudo` en la Raspberry, así que lo hace el dueño:

```bash
scp scripts/demo/crear_base_demo.sh admin@192.168.1.76:~/bin/
ssh -t admin@192.168.1.76 bin/crear_base_demo.sh
```

Además de `campusgo_demo`, este paso da permiso sobre `test_campusgo`, así que **las pruebas
automáticas también corren en la Raspberry** (antes solo en GitHub).

## Llenarla o reiniciarla

Cada vez que se quiera una copia fresca de los datos reales:

```bash
cd ~/mi_proyecto_django
venv/bin/python scripts/demo/preparar_demo.py
```

Solo **lee** la base real. El script se niega a escribir en `campusgo`.

## Usarla

En la Raspberry:

```bash
cd ~/mi_proyecto_django/pweb
DB_NAME=campusgo_demo MEDIA_ROOT=$HOME/campusgo_demo_uploads ../venv/bin/python manage.py runserver 127.0.0.1:8001
```

En tu computadora:

```bash
ssh -N -L 8001:127.0.0.1:8001 admin@192.168.1.76
```

Luego abre http://localhost:8001 y entra con `usuario<id>@demo.test` y la contraseña de
`~/.campusgo_demo`. Cuentas útiles:

| Cuenta | Rol en los datos |
|---|---|
| `usuario21@demo.test` | Comprador con el historial más variado |
| `usuario23@demo.test` | Vendedor con productos activos |
| `usuario1@demo.test` | Administrador |

`DB_NAME` y `MEDIA_ROOT` son variables de entorno nuevas en `settings.py`. Si no se ponen, se usa
la base y las imágenes reales, como siempre.

---

## Recorrido de calidad (30-oct-2026)

Se recorrió la página como comprador, vendedor y administrador, en escritorio y en celular (375 px).
Se revisaron la consola, los desbordes, las etiquetas de accesibilidad y los flujos completos de
favoritos, carrito, compra, inventario y perfil.

### Corregido

| Hallazgo | Corrección |
|---|---|
| En celular, *Usuarios* (admin) medía 571 px de ancho: el formulario se cortaba | Las tarjetas dentro de un grid ya pueden encogerse; la tabla se desplaza dentro de su tarjeta |
| En celular, *Mi perfil* desbordaba 11 px | Igual, y el campo de foto ya no excede su contenedor |
| En celular, las 3 estadísticas del catálogo ocupaban 331 px y cada producto 449 px (catálogo de 10,752 px de alto) | Estadísticas en una fila (81 px) y productos en 2 columnas compactas: el catálogo mide 3,881 px |
| El menú en celular se desliza de lado sin indicarlo | Desvanecido a la derecha que avisa que hay más opciones |
| Al marcar un favorito la página se recargaba y regresaba hasta arriba | Se alterna sin recargar (`fetch`), con un aviso flotante. Sin JavaScript sigue funcionando como antes |
| El corazón no indicaba qué productos ya eran favoritos | Corazón relleno si ya es favorito (`aria-pressed`) |
| El carrito dejaba pedir más unidades de las que hay | Tope de inventario en el carrito, con aviso. El servidor ya lo validaba |
| Se podían comprar productos propios (8 de 31 compras del muestreo eran autocompras) | Tus publicaciones dicen "Es tuya" y no tienen botón de compra; el servidor rechaza la compra |
| Mensajes técnicos al comprar ("Stock insuficiente para producto 34") | "Solo quedan 3 de «Burritos» y pediste 9. Ajusta la cantidad en tu carrito." |
| Un carrito mal formado causaba un error de Python | Mensaje claro, sin detalles técnicos |
| No había confirmación después de comprar | "¡Compra realizada! Ya aparece en tu historial." |
| Tras un despliegue, el navegador podía seguir usando la hoja de estilos vieja | La hoja de estilos y el script llevan una versión en la URL (`?v=…`) que cambia con cada cambio |
| El buscador del catálogo no tenía etiqueta para lectores de pantalla | `aria-label` |

Pruebas automáticas nuevas: `pweb/proyectof/tests_calidad.py` (8). En total, 75 pruebas.

### Pendiente (requiere decisión o es una función nueva)

- **Los vendedores no se enteran de sus ventas.**
  - *Mis productos* no muestra quién compró, cuánto ni el punto de entrega.
  - Cada venta queda en estado "pendiente" para siempre.
  - Para un mercado con entrega en persona, es la función más importante que falta: "Pedidos
    recibidos" para el vendedor (con botón "Entregado") y el estado del pedido en *Mis compras*.
- **Zona horaria.** La Raspberry está en hora de Ciudad de México y en Tijuana es una hora menos,
  así que una compra a las 23:45 aparece como 00:45 del día siguiente. Se corrige cambiando la
  zona de la Raspberry (`sudo timedatectl set-timezone America/Tijuana`). Es una configuración del
  sistema y la decide el dueño.
- **Inicio de sesión sin límite de intentos.** Conviene bloquear unos minutos después de varios
  intentos fallidos.
- **El administrador solo puede eliminar usuarios.** No puede desactivarlos ni cambiar su rol.
- **Al sumar o restar inventario** en *Mis productos*, la página también vuelve hasta arriba.

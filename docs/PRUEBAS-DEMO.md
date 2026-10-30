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

### Segunda ronda: pendientes que se resolvieron

| Hallazgo | Corrección |
|---|---|
| **Los vendedores no se enteraban de sus ventas.** *Mis productos* no decía quién compró, cuánto ni dónde entregar, y cada venta quedaba "pendiente" para siempre | Sección **"📬 Pedidos por entregar"**: producto, cantidad, total, comprador y punto de entrega, con el botón **"✓ Marcar como entregado"**. Debajo, los entregados recientes. El menú muestra un **contador** de pedidos pendientes |
| El comprador no sabía si su compra ya se había entregado | *Mis compras* marca cada compra como **"📬 Por entregar"** o **"✓ Entregado"** |
| Inicio de sesión sin límite de intentos | Tras **5 intentos fallidos** la cuenta se bloquea **10 minutos**. El límite es por cuenta y no por IP: por el túnel de Cloudflare todas las peticiones llegan desde la misma dirección |
| El administrador solo podía eliminar usuarios | Puede **cambiar el rol** (menú desplegable) y **activar o desactivar** cuentas. Una cuenta desactivada conserva su historial pero no puede entrar. Nadie puede modificar su propia cuenta |
| Crear usuarios no validaba la contraseña ni el rol | Mínimo 8 caracteres y solo roles válidos |
| Al sumar o restar inventario la página volvía hasta arriba | Regresa a la tarjeta del producto (`#producto-<id>`) |

Notas de diseño:

- La tabla `ventas` no guarda la cantidad. Se calcula como total ÷ precio, lo que es exacto
  porque la página no permite editar precios. Si algún día se permite, conviene agregar una
  columna `cantidad`.
- `ventas` y `compra_realizada` no comparten un id. Para mostrar el estado en *Mis compras* se
  emparejan por vendedor, producto, importe y la hora de registro (el checkout escribe ambas en
  la misma transacción). Así no hubo que cambiar la estructura de la base real.
- Los pedidos donde el comprador es el mismo vendedor (autocompras antiguas) no aparecen como
  pedidos.

Pruebas automáticas: 10 más en `tests_calidad.py` (85 en total).

### Zona horaria (requiere sudo)

La Raspberry está en hora de Ciudad de México, y en Tijuana es una hora menos: una compra a las
23:45 aparece como 00:45 del día siguiente. El script `scripts/raspberry/zona_horaria_tijuana.sh`
cambia la zona y reinicia MariaDB. Las fechas guardadas no cambian, solo cómo se muestran. Lo
corre el dueño, porque pide la contraseña de sudo:

```bash
ssh -t admin@192.168.1.76 bash mi_proyecto_django/scripts/raspberry/zona_horaria_tijuana.sh
```

### Pendiente

- **Cancelar un pedido** (por ejemplo, si el comprador no llega). Requiere decidir si se
  devuelve el inventario y cómo se refleja en el historial que usa el recomendador.

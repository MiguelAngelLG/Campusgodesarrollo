# Ver CampusGo desde fuera de la red local

La página corre en la Raspberry. Para verla desde cualquier lugar se usa un
**túnel temporal de Cloudflare**, que da una dirección `https://....trycloudflare.com`.

> Es provisional: la dirección **cambia cada vez que se reinicia el túnel**
> o la Raspberry. Siempre pide el enlace actual al dueño del proyecto.

---

## Parte 1 — Para compañeros (solo ver la página)

No necesitas instalar nada ni estar en la misma red.

1. **Pide el enlace actual** al dueño del proyecto (por WhatsApp, Discord, etc.).
   Tiene esta forma: `https://palabras-separadas-por-guiones.trycloudflare.com`
2. **Ábrelo** en cualquier navegador (Chrome, Edge, Firefox, Safari), en
   computadora o celular.
3. Aparece la pantalla de **inicio de sesión de Campus Go**. Entra con tu usuario
   de prueba o usa los botones *Probar Cliente* / *Probar Vendedor*.
4. Navega normalmente. Lo que ves es la versión **oficial** (la que está en `main`).

### Si algo falla

| Lo que ves | Qué significa | Qué hacer |
|---|---|---|
| "This site can't be reached" / error 1033 / 530 | El túnel está apagado o el enlace ya cambió | Pide el enlace nuevo |
| Error **502 Bad Gateway** | El túnel funciona pero Django está apagado | Avisa al dueño para que lo encienda |
| Error **400 Bad Request** | Django no tiene permitido ese dominio | Avisa al dueño (revisar `ALLOWED_HOSTS`) |
| La página carga pero se ve sin estilos o lenta | Conexión lenta de la Raspberry | Recarga la página (F5) |

### Ver un cambio *antes* de que se acepte (Pull Request)

La página del túnel solo muestra lo que ya está en `main`. Para mostrar un cambio
que aún está en revisión, quien lo hizo debe compartir su **Codespace**:

1. En su Codespace: `cd pweb && python manage.py runserver 0.0.0.0:8000`
2. Pestaña **Ports** → clic derecho en el puerto **8000** →
   **Port Visibility** → **Public**.
3. Copiar la dirección (`https://...-8000.app.github.dev`) y pegarla en el Pull Request.

---

## Parte 2 — Para el dueño (encender el túnel y obtener el enlace)

Todo se hace en la Raspberry (`ssh admin@192.168.1.76`).

1. **Verifica que Django esté encendido:**
   ```bash
   pgrep -af "manage.py runserver"
   ```
   Si no aparece nada, enciéndelo:
   ```bash
   cd ~/mi_proyecto_django/pweb
   nohup ../venv/bin/python manage.py runserver 0.0.0.0:8000 > ~/django.log 2>&1 &
   ```

2. **Verifica que el túnel esté encendido:**
   ```bash
   pgrep -af cloudflared
   ```
   Si no aparece nada, enciéndelo:
   ```bash
   nohup ~/bin/cloudflared tunnel --no-autoupdate --url http://localhost:8000 > ~/cloudflared.log 2>&1 &
   ```

3. **Obtén el enlace actual** (espera unos 10 segundos después de encenderlo):
   ```bash
   grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' ~/cloudflared.log | head -n 1
   ```

4. **Compártelo** con tus compañeros.

5. **Para apagar** el acceso externo:
   ```bash
   pkill -f cloudflared
   ```

### Seguridad

- Cualquiera que tenga el enlace puede ver la página. Compártelo solo con el equipo.
- El proyecto tiene `DEBUG = True`: si algo falla, Django muestra detalles internos.
  Apaga el túnel cuando no se esté usando.
- Para algo permanente (dirección fija y acceso solo por correo) se necesita un
  dominio propio y un túnel con nombre de Cloudflare + Cloudflare Access.

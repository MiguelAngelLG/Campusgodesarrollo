# Versiones y rollback

Cada vez que se acepta un Pull Request, el despliegue a la Raspberry
(`.github/workflows/deploy.yml`) hace esto:

1. **Respalda la base de datos** en `~/respaldos/` de la Raspberry
   (se guardan los 15 más recientes).
2. Actualiza el código y revisa el proyecto (`manage.py check`).
3. Si todo sale bien, **marca la versión** con una etiqueta
   `deploy-AAAA-MM-DD-HHMM-commit` (se ven en GitHub → *Tags*).
4. Si la revisión falla, **regresa solo** a la versión anterior.

`manage.py check` detecta errores de configuración e importación, pero **no**
errores que solo aparecen al usar la página (por ejemplo, un error dentro de
una vista). Para esos casos se usa el rollback manual.

---

## Opción 1 — Rollback a una versión (recomendada)

Regresa todo el proyecto a como estaba en un despliegue anterior.

1. En GitHub, abre el repositorio → pestaña **Actions**.
2. En la lista de la izquierda, elige **Rollback**.
3. Botón **Run workflow** (a la derecha).
4. En *Etiqueta a la que regresar*:
   - **Déjalo vacío** para regresar a la versión anterior a la actual, o
   - escribe una etiqueta concreta (cópiala de la pestaña *Tags* del repo).
5. Presiona **Run workflow** y espera a que salga la palomita verde.

Qué pasa: se crea en `main` un commit llamado `Rollback a deploy-...` con el
contenido de esa versión y la Raspberry se actualiza. El historial no se borra,
así que el cambio con errores se puede corregir y volver a mandar en un
Pull Request nuevo.

## Opción 2 — Deshacer solo un Pull Request

Útil si el problema es de un PR concreto y después entraron otros que sí sirven.

1. Abre el Pull Request que causó el problema (pestaña **Pull requests** →
   *Closed*).
2. Abajo, botón **Revert**. GitHub crea un PR nuevo que deshace ese cambio.
3. Acepta ese PR nuevo (**Merge pull request**). La Raspberry se actualiza sola.

## Restaurar la base de datos

El rollback **solo regresa el código**. Si un cambio dañó datos, restaura el
respaldo correspondiente en la Raspberry (`ssh admin@192.168.1.76`):

```bash
ls -lt ~/respaldos/                       # ver respaldos (el nombre trae fecha y commit)
gunzip -c ~/respaldos/ARCHIVO.sql.gz | mysql -u campusgo_user -p campusgo
```

> Restaurar reemplaza los datos actuales por los del respaldo: lo que se haya
> guardado después de esa fecha se pierde.

## Si algo no funciona

- **El rollback dice que no existe la versión:** revisa el nombre exacto en
  *Tags*; el mensaje de error muestra las 15 versiones disponibles.
- **El rollback falla al hacer push:** alguien aceptó otro PR al mismo tiempo.
  Vuelve a correr el rollback.
- **La página sigue con el error:** confirma en la Raspberry con
  `git -C ~/mi_proyecto_django log --oneline -1` que está en el commit `Rollback a ...`.

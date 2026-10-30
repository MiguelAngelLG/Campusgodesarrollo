# Cómo trabajar en CampusGo

## 1. Abrir el proyecto en la nube (Codespaces)

En GitHub: botón verde **Code** → pestaña **Codespaces** → **Create codespace on main**.

Se abre VS Code en el navegador con Python, Django y una base MariaDB de prueba
(misma estructura que la de producción, sin datos). Para correr el proyecto:

```bash
cd pweb
python manage.py runserver 0.0.0.0:8000
```

## 2. Hacer cambios

```bash
git switch -c mi-cambio          # crea tu rama
# ... editar ...
git add .
git commit -m "Describe tu cambio"
git push -u origin mi-cambio
```

Después abre un **Pull Request** hacia `main` en GitHub.

Trabaja con ramas **dentro de este repositorio**, no con un *fork*. Como el repo es
privado, GitHub no corre las pruebas automáticas en los PR que vienen de un fork.

## 3. Revisión y publicación

El dueño del repo revisa el Pull Request. Al aceptarlo (Merge), GitHub Actions
actualiza automáticamente el proyecto en la Raspberry (`.github/workflows/deploy.yml`).

No se hacen cambios directos a `main` ni en la Raspberry: todo entra por Pull Request.

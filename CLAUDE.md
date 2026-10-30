# Campus Go — guía para Claude

Antes de cualquier tarea, lee el contexto maestro del proyecto: requisitos del profesor,
diagnóstico, plan por entrega y reglas de trabajo.

@docs/CONTEXTO_MAESTRO.md

## Comandos útiles

```bash
cd pweb
python manage.py runserver 0.0.0.0:8000
python manage.py test proyectof recomendador --noinput   # necesita MariaDB (Codespaces la trae)
python manage.py muestreo        # historial limpio
python manage.py perfil          # perfiles de consumo
python manage.py probar_ia 21 --simular
```

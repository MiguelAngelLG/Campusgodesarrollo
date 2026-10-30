# Campus Go — guía para agentes de IA

Lee primero [docs/CONTEXTO_MAESTRO.md](docs/CONTEXTO_MAESTRO.md). Contiene:
- lo que exige el profesor: un sistema experto con hechos, reglas, backtracking y explicación,
  al estilo Prolog pero implementado en Python;
- qué existe hoy;
- el plan por entrega;
- las reglas de trabajo.

Resumen de las reglas de trabajo:

- Todo cambio entra por Pull Request desde una rama del repo y debe pasar las pruebas.
- No modificar datos reales ni subir secretos (las llaves van en `.env`).
- Cada regla del sistema experto lleva ID, prioridad y explicación, y vive en la base de conocimiento.
- Documentar cada avance en `docs/materia-ia/BITACORA.md`.
- Español en código, comentarios y documentación.

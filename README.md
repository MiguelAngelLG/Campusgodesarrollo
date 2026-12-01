# Campus Go

> **📘 Profesor: empiece aquí → [Guía para revisar el código](GUIA_PROFESOR.md)**
> (punto de entrada del programa, motor de inferencia estilo Prolog, base de conocimiento
> R01–R25, A\*, pruebas y documentación, con enlaces a la línea exacta de cada parte).

Marketplace universitario donde los estudiantes compran y venden productos entre ellos.
Proyecto de la materia de **Inteligencia Artificial** (ISC, Instituto Tecnológico de Tijuana) del
**Equipo 2 — Los Zonicos**.

**Objetivo del proyecto:** integrar a Campus Go un **sistema de recomendación de productos con IA**
basado en el historial y perfil de consumo de cada usuario. Ver [docs/materia-ia](docs/materia-ia/README.md).

## Lo que ya hace la plataforma

- Registro e inicio de sesión con roles: comprador, vendedor y admin.
- Catálogo con búsqueda y filtros, carrito, checkout e historial de compras.
- Favoritos, publicación de productos e inventario.
- Perfil con foto y administración de usuarios.

**Tecnología:** Django 6 · MariaDB · desplegado en una Raspberry Pi.

## Equipo 2 — Los Zonicos

| Integrante | Rol |
|---|---|
| López Garibay Miguel Ángel | Líder de equipo / coordinación general |
| Navarro Ambriz Ariana | Análisis y documentación |
| Osorio Hernández Dulce Verenice | Diseño y análisis del sistema |
| Parra García Juan Martín | Base de datos y gestión de información |
| Ramírez Guerra Marcos Yeran | Desarrollo de funciones de la aplicación |

## Documentación

| Documento | Para qué |
|---|---|
| [docs/CONTEXTO_MAESTRO.md](docs/CONTEXTO_MAESTRO.md) | **Empieza aquí.** Requisitos del profesor, diagnóstico, plan por entrega y reglas de trabajo (también para asistentes de IA). |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Cómo trabajar: Codespaces, ramas y Pull Requests. |
| [docs/materia-ia/](docs/materia-ia/README.md) | Entregables de la materia: anteproyecto, examen, base de conocimiento y equipo. |
| [docs/ACCESO-EXTERNO.md](docs/ACCESO-EXTERNO.md) | Ver la página desde fuera de la red local. |
| [docs/PRUEBAS-DEMO.md](docs/PRUEBAS-DEMO.md) | Copia de pruebas anonimizada para probar sin tocar los datos reales; recorrido de calidad. |
| [docs/ROLLBACK.md](docs/ROLLBACK.md) | Versiones desplegadas y cómo regresar a una anterior. |

## Flujo de trabajo

1. Abre el repo en **Codespaces** (Code → Codespaces), con Python y MariaDB ya configurados.
2. Crea una rama, haz tus cambios y abre un **Pull Request**.
3. GitHub corre las **pruebas automáticas**. Al aceptar el PR, la **Raspberry se actualiza sola**.

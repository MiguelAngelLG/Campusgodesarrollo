"""Corredor de pruebas de Campus Go.

Los modelos son managed = False (las tablas ya existen en MariaDB), así que Django
no las crea en la base de pruebas. Este corredor crea la base de pruebas como siempre
(test_campusgo) y después carga en ella la estructura de .devcontainer/schema.sql.
Nunca toca la base real: Django siempre trabaja sobre test_<nombre>.
"""
from pathlib import Path

from django.conf import settings
from django.db import connections
from django.test.runner import DiscoverRunner

ESQUEMA = Path(settings.BASE_DIR).parent / '.devcontainer' / 'schema.sql'


def sentencias_del_esquema():
    lineas = [
        linea for linea in ESQUEMA.read_text(encoding='utf-8').splitlines()
        if not linea.startswith('--')
    ]
    for sentencia in '\n'.join(lineas).split(';\n'):
        if sentencia.strip():
            yield sentencia


class CampusGoTestRunner(DiscoverRunner):

    def setup_databases(self, **kwargs):
        configuracion = super().setup_databases(**kwargs)

        # Si las pruebas elegidas no usan base de datos, Django no crea test_<nombre> y
        # la conexión sigue apuntando a la base real: ahí nunca se carga el esquema
        # (schema.sql empieza cada tabla con DROP TABLE).
        if not connections['default'].settings_dict['NAME'].startswith('test_'):
            return configuracion

        with connections['default'].cursor() as cursor:
            for sentencia in sentencias_del_esquema():
                cursor.execute(sentencia)

        return configuracion

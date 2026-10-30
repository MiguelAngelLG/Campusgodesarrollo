from pathlib import Path

from django.db import connection

HOJA_DE_ESTILOS = Path(__file__).parent / 'static' / 'proyectof' / 'campusgo.css'


def usuario_sesion(request):
    """Datos del usuario con sesión iniciada, disponibles en todas las plantillas
    (la barra lateral los usa aunque la vista no los mande)."""
    return {
        'usuario_id': request.session.get('usuario_id'),
        'usuario_nombre': request.session.get('usuario_nombre'),
        'usuario_rol': request.session.get('usuario_rol'),
        'usuario_avatar': request.session.get('usuario_avatar'),
    }


def pedidos_pendientes(request):
    """Cuántos pedidos tiene por entregar el vendedor (el menú lo muestra junto a "Mis productos")."""
    if request.session.get('usuario_rol') not in ('vendedor', 'admin'):
        return {}
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM ventas WHERE vendedor_id = %s AND estado = 'pendiente' AND comprador_id <> vendedor_id",
            [request.session.get('usuario_id')])
        return {'pedidos_pendientes': cursor.fetchone()[0]}


def version_estaticos(request):
    """Número que cambia cada vez que cambia la hoja de estilos (?v=…), para que el navegador
    descargue la versión nueva después de un despliegue en vez de usar la que tenía guardada."""
    try:
        return {'version_estaticos': int(HOJA_DE_ESTILOS.stat().st_mtime)}
    except OSError:
        return {'version_estaticos': 0}

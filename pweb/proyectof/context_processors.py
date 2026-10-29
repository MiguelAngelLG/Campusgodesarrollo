def usuario_sesion(request):
    """Datos del usuario con sesión iniciada, disponibles en todas las plantillas
    (la barra lateral los usa aunque la vista no los mande)."""
    return {
        'usuario_id': request.session.get('usuario_id'),
        'usuario_nombre': request.session.get('usuario_nombre'),
        'usuario_rol': request.session.get('usuario_rol'),
        'usuario_avatar': request.session.get('usuario_avatar'),
    }

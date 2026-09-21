from django.contrib import admin
from .models import Usuarios, Productos, Ventas, Carrito, CompraRealizada, Favoritos, Notificaciones
# Register your models here.

admin.site.register(Usuarios)
admin.site.register(Productos)
admin.site.register(Ventas)
admin.site.register(Carrito)
admin.site.register(CompraRealizada)
admin.site.register(Favoritos)
admin.site.register(Notificaciones)

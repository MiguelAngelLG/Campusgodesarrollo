"""
URL configuration for pweb project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static

from proyectof import views
from recomendador import views as recomendador_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.login_view, name='login'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('registro/', views.registro, name='registro'),
    path('perfil/', views.perfil, name='perfil'),
    path('para-ti/', recomendador_views.para_ti, name='para_ti'),
    path('para-ti/ia/', recomendador_views.sugerencia_ia, name='sugerencia_ia'),
    path('carrito/sincronizar/', recomendador_views.sincronizar_carrito, name='sincronizar_carrito'),
    path('catalogo', views.catalogo, name='catalogo'),


path('favoritos/', views.favoritos, name='favoritos'),
path('agregar-favorito/<int:producto_id>/', views.agregar_favorito, name='agregar_favorito'),
path('quitar-favorito/<int:producto_id>/', views.quitar_favorito, name='quitar_favorito'),
path('favorito/<int:producto_id>/alternar/', views.alternar_favorito, name='alternar_favorito'),

path('mis-compras/', views.mis_compras, name='mis_compras'),
path('checkout/', views.checkout, name='checkout'),
path('publicar-producto/', views.publicar_producto, name='publicar_producto'),
path('mis-ventas/', views.mis_ventas, name='mis_ventas'),

path('administrar-usuarios/', views.administrar_usuarios, name='administrar_usuarios')
]

urlpatterns += static(
settings.MEDIA_URL,
document_root=settings.MEDIA_ROOT
)
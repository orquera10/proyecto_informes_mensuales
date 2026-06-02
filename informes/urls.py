from django.urls import path

from . import views

app_name = "informes"

urlpatterns = [
    path("registro/", views.registro_usuario, name="registro"),
    path("usuarios/<int:user_pk>/aprobar/<str:token>/", views.aprobar_usuario, name="aprobar_usuario"),
    path("", views.inicio, name="inicio"),
    path("informes/nuevo/", views.crear_informe, name="crear"),
    path("informes/exportar-mes/", views.exportar_mes_completo, name="exportar_mes"),
    path("informes/<int:pk>/", views.detalle_informe, name="detalle"),
    path("informes/<int:pk>/exportar/", views.exportar_informe, name="exportar"),
    path("informes/<int:informe_pk>/parte-1/nueva/", views.crear_parte1, name="crear_parte1"),
    path("informes/<int:informe_pk>/parte-2/nueva/", views.crear_parte2, name="crear_parte2"),
]

from django.urls import path
from . import views

app_name = 'reporte_monitoreo'

urlpatterns = [

    # ── Páginas generales ──────────────────────────────────────────────────
    path('', views.landing, name='landing'),
    path('login/', views.login_view, name='login'),

    # ── Dashboard / coordinación ───────────────────────────────────────────
    path('inicio/', views.inicio, name='inicio_alt'),
    path('coordinacion/', views.inicio, name='inicio'),
    path('coordinacion/index/', views.index, name='index'),
    path('coordinacion/asistencia-ambiente/', views.asistencia_ambiente, name='asistencia_ambiente'),
    path('coordinacion/asistencia-sede/', views.asistencia_sede, name='asistencia_sede'),
    path('coordinacion/crear-novedad/', views.crear_novedad_panel, name='crear_novedad'),
    path('coordinacion/justificaciones/', views.justificaciones, name='justificaciones'),
    path('coordinacion/mi-perfil/', views.mi_perfil, name='mi_perfil'),

    # ── Novedades CRUD clásico ─────────────────────────────────────────────
    path('novedades/', views.listar_novedades, name='listar_novedades'),
    path('novedades/crear/', views.crear_novedad, name='crear_novedad_form'),
    path('novedades/<int:pk>/editar/', views.actualizar_novedad, name='actualizar_novedad'),
    path('novedades/<int:pk>/eliminar/', views.eliminar_novedad, name='eliminar_novedad'),
    path('novedades/<int:pk>/adjunto/', views.ver_adjunto, name='ver_adjunto'),

    # ── Exportación ───────────────────────────────────────────────────────
    path('novedades/export/excel/', views.exportar_novedades_excel, name='exportar_novedades_excel'),
    path('novedades/export/pdf/', views.exportar_novedades_pdf, name='exportar_novedades_pdf'),

    # ── API REST ──────────────────────────────────────────────────────────
    path('api/novedades/', views.api_listar_novedades, name='api_listar_novedades'),
    path('api/novedades/crear/', views.api_crear_novedad, name='api_crear_novedad'),
    path('api/novedades/<int:pk>/', views.api_novedad_detalle, name='api_novedad_detalle'),
    path('api/fichas/', views.api_listar_fichas, name='api_listar_fichas'),
    path('api/instructores/', views.api_listar_instructores, name='api_listar_instructores'),
]

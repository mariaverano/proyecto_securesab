"""
URL configuration for SecureSab project.
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),

    # Módulo 1: Reporte y Monitoreo
    path('', include('apps.reporte_monitoreo.urls')),

    # Módulo 2: Acceso y Autenticación Dactilar
    path('acceso/', include('apps.acceso_autenticacion_dactilar.urls')),

    # Módulo 3: Gestión de Asistencia y Justificación
    path('asistencia/', include('apps.gestion_asistencia_justificacion.urls')),

    # Módulo 4: Seguridad y Administración
    path('seguridad/', include('apps.seguridad_administracion.urls')),
]

# Servir archivos media en desarrollo
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    

from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, HttpResponse, FileResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from django.db.models import Q
from django.utils import timezone
from django.template.loader import render_to_string
from django.core.serializers.json import DjangoJSONEncoder
from django.core.files.storage import default_storage
from django.conf import settings
from datetime import datetime, timedelta
from io import BytesIO
from urllib.parse import quote
from pathlib import Path
import json
import uuid
import pandas as pd
from openpyxl.utils import get_column_letter
from xhtml2pdf import pisa

from .models import (
    Novedad,
    Usuarios,
    Ficha,
    AsistenciaSede,
    AsistenciaAmbiente,
    Justificacion,
)


def _obtener_coordinador_principal():
    coordinador = Usuarios.objects.filter(
        Q(correo__icontains='coordinador')
        | Q(correo__icontains='coord')
    ).order_by('id_usuario').first()

    if coordinador:
        return coordinador

    # Fallback por nombre si no existe correo de coordinador.
    coordinador = Usuarios.objects.filter(
        nombre__iexact='laura',
        apellido__iexact='martinez'
    ).order_by('id_usuario').first()

    if coordinador:
        return coordinador

    return Usuarios.objects.order_by('id_usuario').first()


def _filtrar_novedades_request(request):
    search = request.GET.get('search', '').strip()
    estado = request.GET.get('estado', '').strip()
    tipo = request.GET.get('tipo', '').strip()

    novedades = Novedad.objects.select_related(
        'id_coordinador', 'id_instructor', 'id_ficha'
    ).all().order_by('-fecha', '-id_novedad')

    if search:
        novedades = novedades.filter(
            Q(titulo__icontains=search)
            | Q(descripcion__icontains=search)
            | Q(id_ficha__numeroficha__icontains=search)
            | Q(id_instructor__nombre__icontains=search)
            | Q(id_instructor__apellido__icontains=search)
        )

    if estado:
        novedades = novedades.filter(estado=estado)

    if tipo:
        novedades = novedades.filter(tipo=tipo)

    return novedades


def _extraer_payload_request(request):
    content_type = (request.content_type or '').lower()

    if 'application/json' in content_type:
        try:
            raw = request.body.decode('utf-8') if request.body else '{}'
            return json.loads(raw or '{}')
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}

    # Para multipart/form-data o x-www-form-urlencoded.
    return request.POST.dict() if request.POST else {}


def _guardar_archivo_adjunto(request):
    archivo = request.FILES.get('archivo')
    if not archivo:
        return None

    nombre_seguro = f"{uuid.uuid4().hex}_{archivo.name}"
    ruta_relativa = f"novedades_adjuntos/{nombre_seguro}"
    ruta_guardada = default_storage.save(ruta_relativa, archivo)
    return ruta_guardada


def _nombre_archivo_exportacion(prefijo):
    fecha = timezone.localdate().strftime('%Y-%m-%d')
    return f'{prefijo}_{fecha}'


def _filas_exportacion_novedades(novedades):
    filas = []
    for n in novedades:
        instructor = ''
        if n.id_instructor:
            instructor = f"{n.id_instructor.nombre or ''} {n.id_instructor.apellido or ''}".strip()

        filas.append({
            'Fecha': n.fecha.strftime('%Y-%m-%d') if n.fecha else '',
            'Ficha': n.id_ficha.numeroficha if n.id_ficha else '',
            'Titulo': n.titulo or '',
            'Descripcion': n.descripcion or '',
            'Respuesta': n.respuesta or '',
            'Instructor': instructor,
            'Tipo': n.tipo or '',
            'Estado': n.estado or '',
            'Adjunto': n.archivo_adjunto or '',
        })

    return filas


@require_http_methods(["GET"])
def exportar_novedades_excel(request):
    novedades = _filtrar_novedades_request(request)

    columnas = [
        'Fecha', 'Ficha', 'Titulo', 'Descripcion', 'Respuesta',
        'Instructor', 'Tipo', 'Estado', 'Adjunto'
    ]
    df = pd.DataFrame(_filas_exportacion_novedades(novedades), columns=columnas)

    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Novedades', index=False)
        worksheet = writer.sheets['Novedades']

        for idx, col_name in enumerate(df.columns, start=1):
            ancho_columna = max(len(str(col_name)), 12)
            if not df.empty:
                ancho_columna = max(ancho_columna, int(df[col_name].astype(str).str.len().max()) + 2)
            worksheet.column_dimensions[get_column_letter(idx)].width = min(ancho_columna, 50)

    nombre = f"{_nombre_archivo_exportacion('novedades')}.xlsx"
    response = HttpResponse(output.getvalue())
    response['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(nombre)}"
    return response


@require_http_methods(["GET"])
def exportar_novedades_pdf(request):
    novedades = _filtrar_novedades_request(request)

    filtros = {
        'search': request.GET.get('search', '').strip(),
        'estado': request.GET.get('estado', '').strip(),
        'tipo': request.GET.get('tipo', '').strip(),
    }
    filas = _filas_exportacion_novedades(novedades)

    html = render_to_string('coordinacion/reporte-novedades-pdf.html', {
        'filas': filas,
        'total': len(filas),
        'filtros': filtros,
        'generado': timezone.localtime(),
    })

    output = BytesIO()
    pdf_status = pisa.CreatePDF(src=html, dest=output, encoding='utf-8')
    if pdf_status.err:
        return JsonResponse({
            'success': False,
            'message': 'No se pudo generar el PDF en este momento.'
        }, status=500)

    nombre = f"{_nombre_archivo_exportacion('novedades')}.pdf"
    response = HttpResponse(output.getvalue())
    response['Content-Type'] = 'application/pdf'
    response['Content-Disposition'] = f"attachment; filename*=UTF-8''{quote(nombre)}"
    return response


# Vistas para renderizar HTML

def landing(request):
    return render(request, 'landing.html')


def login_view(request):
    return render(request, 'login.html')


@never_cache
def inicio(request):
    hoy = timezone.localdate()
    coordinador = _obtener_coordinador_principal()

    nombre_coordinador = ''
    apellido_coordinador = ''
    correo_coordinador = ''
    if coordinador:
        nombre_coordinador = coordinador.nombre or ''
        apellido_coordinador = coordinador.apellido or ''
        correo_coordinador = coordinador.correo or ''

    nombre_completo_coordinador = f"{nombre_coordinador} {apellido_coordinador}".strip() or 'Coordinador'

    total_fichas_activas = Ficha.objects.filter(
        Q(estado__iexact='activa') | Q(estado__iexact='activo')
    ).count()
    if total_fichas_activas == 0:
        total_fichas_activas = Ficha.objects.count()

    total_aprendices = Usuarios.objects.filter(
        id_ficha__isnull=False
    ).exclude(
        Q(nombre__icontains='instructor') | Q(nombre__icontains='coordinador')
    ).count()

    presentes_sede_hoy = AsistenciaSede.objects.filter(
        fecha=hoy,
        estado_asistencia__icontains='present'
    ).count()

    justificaciones_pendientes = Justificacion.objects.filter(
        Q(estado__iexact='pendiente') | Q(estado__icontains='en espera')
    ).count()

    total_asistencia_sede_hoy = AsistenciaSede.objects.filter(fecha=hoy).count()
    porcentaje_asistencia_hoy = 0
    if total_asistencia_sede_hoy > 0:
        porcentaje_asistencia_hoy = round((presentes_sede_hoy / total_asistencia_sede_hoy) * 100, 1)

    inicio_semana = hoy - timedelta(days=hoy.weekday())
    labels_semana = ['Lun', 'Mar', 'Mie', 'Jue', 'Vie']
    presentes_semana = []
    ausentes_semana = []
    tardanzas_semana = []

    for offset in range(5):
        fecha = inicio_semana + timedelta(days=offset)
        presentes_semana.append(
            AsistenciaAmbiente.objects.filter(
                fecha=fecha,
                estado_asistencia__icontains='present'
            ).count()
        )
        ausentes_semana.append(
            AsistenciaAmbiente.objects.filter(
                fecha=fecha,
                estado_asistencia__icontains='ausent'
            ).count()
        )
        tardanzas_semana.append(
            AsistenciaAmbiente.objects.filter(
                fecha=fecha,
                estado_asistencia__icontains='tard'
            ).count()
        )

    novedades_pendientes = Novedad.objects.filter(estado__icontains='pend').count()
    novedades_en_proceso = Novedad.objects.filter(
        Q(estado__icontains='proceso') | Q(estado__icontains='curso')
    ).count()
    novedades_resueltas = Novedad.objects.filter(
        Q(estado__icontains='resuel') | Q(estado__icontains='cerr')
    ).count()

    dashboard_data = {
        'labels_semana': labels_semana,
        'presentes_semana': presentes_semana,
        'ausentes_semana': ausentes_semana,
        'tardanzas_semana': tardanzas_semana,
        'novedades': [novedades_pendientes, novedades_en_proceso, novedades_resueltas],
    }

    context = {
        'coordinador_nombre': nombre_completo_coordinador,
        'coordinador_primer_nombre': nombre_coordinador or nombre_completo_coordinador,
        'coordinador_correo': correo_coordinador,
        'total_fichas_activas': total_fichas_activas,
        'total_aprendices': total_aprendices,
        'presentes_sede_hoy': presentes_sede_hoy,
        'justificaciones_pendientes': justificaciones_pendientes,
        'porcentaje_asistencia_hoy': porcentaje_asistencia_hoy,
        'fecha_dashboard': hoy,
        'dashboard_data_json': json.dumps(dashboard_data, cls=DjangoJSONEncoder),
    }

    return render(request, 'coordinacion/inicio.html', context)


def index(request):
    return render(request, 'coordinacion/index.html')


def asistencia_ambiente(request):
    return render(request, 'coordinacion/asistencia-ambiente.html')


def asistencia_sede(request):
    return render(request, 'coordinacion/asistencia-sede.html')


def crear_novedad_panel(request):
    return render(request, 'coordinacion/crear-novedad.html')


def crear_novedad(request):
    if request.method == "POST":
        titulo = request.POST.get("titulo")
        descripcion = request.POST.get("descripcion")
        tipo = request.POST.get("tipo")
        id_instructor = request.POST.get("id_instructor")
        id_ficha = request.POST.get("id_ficha")

        instructor = Usuarios.objects.get(pk=id_instructor)

        ficha = None
        if id_ficha:
            ficha = Ficha.objects.get(pk=id_ficha)

        Novedad.objects.create(
            id_coordinador=obtener_coordinador_actual(request),
            id_instructor=instructor,
            id_ficha=ficha,
            titulo=titulo,
            descripcion=descripcion,
            tipo=tipo,
            estado="Pendiente",
            fecha=datetime.now().date()
        )

        return redirect('reporte_monitoreo:listar_novedades')

    fichas = Ficha.objects.all()
    instructores = Usuarios.objects.all()

    context = {
        'fichas': fichas,
        'instructores': instructores,
    }

    return render(request, 'novedades/crear.html', context)


def justificaciones(request):
    return render(request, 'coordinacion/justificaciones.html')


def mi_perfil(request):
    coordinador = _obtener_coordinador_principal()

    nombre = ''
    apellido = ''
    correo = ''
    cedula = ''
    telefono = ''

    if coordinador:
        nombre = coordinador.nombre or ''
        apellido = coordinador.apellido or ''
        correo = coordinador.correo or ''
        cedula = coordinador.cedula or ''
        telefono = coordinador.telefono or ''

    nombre_completo = f"{nombre} {apellido}".strip() or 'Coordinador'

    # Fecha de ingreso y último acceso: preferir User autenticado;
    # fallback a sesión para este flujo de login basado en front-end.
    fecha_ingreso_dt = None
    ultimo_acceso_dt = None
    now = timezone.now()

    user = getattr(request, 'user', None)
    if user and getattr(user, 'is_authenticated', False):
        fecha_ingreso_dt = getattr(user, 'date_joined', None)
        ultimo_acceso_dt = getattr(user, 'last_login', None)

    def _parse_session_dt(value):
        if not value:
            return None
        try:
            dt = datetime.fromisoformat(value)
        except (TypeError, ValueError):
            return None
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt

    if not fecha_ingreso_dt:
        fecha_ingreso_dt = _parse_session_dt(request.session.get('fecha_ingreso_at'))
        if not fecha_ingreso_dt:
            fecha_ingreso_dt = now
            request.session['fecha_ingreso_at'] = now.isoformat()

    if not ultimo_acceso_dt:
        ultimo_acceso_dt = now
        request.session['ultimo_acceso_at'] = now.isoformat()

    # Helper para formatear en español sin depender de la localización del sistema
    def _format_fecha(dt):
        if not dt:
            return 'Sin dato'
        meses = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']
        dt_local = timezone.localtime(dt)
        nombre_mes = meses[dt_local.month - 1].capitalize()
        return f"{dt_local.day} de {nombre_mes}, {dt_local.year}"

    def _format_ultimo(dt):
        if not dt:
            return 'Sin dato'
        now = timezone.localtime(timezone.now())
        dt_local = timezone.localtime(dt)
        hora = dt_local.strftime('%I:%M %p').lstrip('0')
        meses = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre']
        nombre_mes = meses[dt_local.month - 1].capitalize()
        if dt_local.date() == now.date():
            return f"Hoy, {hora}"
        return f"{dt_local.day} de {nombre_mes}, {dt_local.year}, {hora}"

    fecha_ingreso_str = _format_fecha(fecha_ingreso_dt)
    ultimo_acceso_str = _format_ultimo(ultimo_acceso_dt)

    context = {
        'coordinador_nombre': nombre_completo,
        'coordinador_primer_nombre': nombre or nombre_completo,
        'coordinador_correo': correo,
        'coordinador_cedula': cedula,
        'coordinador_telefono': telefono,
        'fecha_ingreso_str': fecha_ingreso_str,
        'ultimo_acceso_str': ultimo_acceso_str,
    }

    return render(request, 'coordinacion/mi-perfil.html', context)


# LISTAR NOVEDADES (vista clasica)

def listar_novedades(request):
    search = request.GET.get('search')

    novedades = Novedad.objects.all()

    if search:
        novedades = novedades.filter(titulo__icontains=search)

    context = {
        'novedades': novedades,
    }

    return render(request, 'novedades/listar.html', context)


# ACTUALIZAR NOVEDAD (vista clasica)

def actualizar_novedad(request, pk):
    novedad = get_object_or_404(Novedad, pk=pk)

    if request.method == "POST":
        novedad.titulo = request.POST.get("titulo")
        novedad.descripcion = request.POST.get("descripcion")
        novedad.tipo = request.POST.get("tipo")
        novedad.estado = request.POST.get("estado")

        id_instructor = request.POST.get("id_instructor")
        id_ficha = request.POST.get("id_ficha")

        if id_instructor:
            novedad.id_instructor = Usuarios.objects.get(pk=id_instructor)

        if id_ficha:
            novedad.id_ficha = Ficha.objects.get(pk=id_ficha)
        else:
            novedad.id_ficha = None

        novedad.save()

        return redirect('reporte_monitoreo:listar_novedades')

    fichas = Ficha.objects.all()
    instructores = Usuarios.objects.all()

    context = {
        'novedad': novedad,
        'fichas': fichas,
        'instructores': instructores,
    }

    return render(request, 'novedades/editar.html', context)


# ELIMINAR NOVEDAD (vista clasica)

def eliminar_novedad(request, pk):
    novedad = get_object_or_404(Novedad, pk=pk)
    novedad.delete()
    return redirect('reporte_monitoreo:listar_novedades')


@require_http_methods(["GET"])
def ver_adjunto(request, pk):
    novedad = get_object_or_404(Novedad, pk=pk)
    ruta_adjunto = (novedad.archivo_adjunto or '').strip().replace('\\', '/')

    if not ruta_adjunto:
        raise Http404('La novedad no tiene archivo adjunto.')

    # Si es un enlace externo, redirigir directamente.
    if ruta_adjunto.startswith('http://') or ruta_adjunto.startswith('https://'):
        return redirect(ruta_adjunto)

    if ruta_adjunto.startswith('/media/'):
        ruta_adjunto = ruta_adjunto[len('/media/'):]
    elif ruta_adjunto.startswith('media/'):
        ruta_adjunto = ruta_adjunto[len('media/'):]

    media_root = Path(settings.MEDIA_ROOT).resolve()
    archivo_path = (media_root / ruta_adjunto).resolve()

    # Bloquea path traversal y rutas fuera de MEDIA_ROOT.
    if not str(archivo_path).startswith(str(media_root)):
        raise Http404('Ruta de adjunto invalida.')

    if not archivo_path.is_file():
        nombre_base = Path(ruta_adjunto).name
        nombre_sin_extension = Path(ruta_adjunto).stem

        # Compatibilidad con registros legacy: se guardaba solo el nombre del archivo
        # pero físicamente se almacena con prefijo UUID en media/novedades_adjuntos.
        candidatos = []

        carpeta_adjuntos = media_root / 'novedades_adjuntos'
        candidato_directo = carpeta_adjuntos / nombre_base
        if candidato_directo.is_file():
            candidatos.append(candidato_directo)

        if carpeta_adjuntos.exists():
            candidatos.extend(p for p in carpeta_adjuntos.glob(f'*_{nombre_base}') if p.is_file())
            candidatos.extend(p for p in carpeta_adjuntos.glob(f'*_{nombre_sin_extension}.*') if p.is_file())
            candidatos.extend(p for p in carpeta_adjuntos.glob(f'{nombre_sin_extension}.*') if p.is_file())

        if not candidatos:
            candidatos.extend(p for p in media_root.rglob(nombre_base) if p.is_file())
            candidatos.extend(p for p in media_root.rglob(f'{nombre_sin_extension}.*') if p.is_file())

        if candidatos:
            archivo_path = candidatos[0].resolve()

            # Auto-reparar la ruta en BD para evitar nuevas busquedas.
            try:
                novedad.archivo_adjunto = str(archivo_path.relative_to(media_root)).replace('\\', '/')
                novedad.save(update_fields=['archivo_adjunto'])
            except Exception:
                pass
        else:
            raise Http404('Archivo adjunto no encontrado.')

    return FileResponse(archivo_path.open('rb'), as_attachment=False, filename=archivo_path.name)


# Funciones auxiliares

def obtener_coordinador_actual(request):
    return _obtener_coordinador_principal()


def serializar_novedad(novedad):
    return {
        'id': novedad.id_novedad,
        'titulo': novedad.titulo or '',
        'descripcion': novedad.descripcion or '',
        'tipo': novedad.tipo or '',
        'fecha': novedad.fecha.strftime('%Y-%m-%d') if novedad.fecha else '',
        'estado': novedad.estado or 'Pendiente',
        'respuesta': novedad.respuesta or '',
        'respuesta_instructor': novedad.respuesta_instructor or '',
        'archivo': novedad.archivo_adjunto or '',
        'ficha': novedad.id_ficha.numeroficha if novedad.id_ficha else '',
        'id_ficha': novedad.id_ficha.id_ficha if novedad.id_ficha else None,
        'instructor': (
            f"{novedad.id_instructor.nombre or ''} {novedad.id_instructor.apellido or ''}".strip()
            if novedad.id_instructor else ''
        ),
        'id_instructor': novedad.id_instructor.id_usuario if novedad.id_instructor else None,
    }


# API - LISTAR

@csrf_exempt
@require_http_methods(["GET"])
def api_listar_novedades(request):
    try:
        search = request.GET.get('search', '').strip()
        estado = request.GET.get('estado', '').strip()
        tipo = request.GET.get('tipo', '').strip()

        novedades = Novedad.objects.select_related(
            'id_coordinador', 'id_instructor', 'id_ficha'
        ).all().order_by('-fecha', '-id_novedad')

        if search:
            novedades = novedades.filter(
                Q(titulo__icontains=search)
                | Q(descripcion__icontains=search)
                | Q(id_ficha__numeroficha__icontains=search)
                | Q(id_instructor__nombre__icontains=search)
                | Q(id_instructor__apellido__icontains=search)
            )

        if estado:
            novedades = novedades.filter(estado=estado)

        if tipo:
            novedades = novedades.filter(tipo=tipo)

        data = {
            'success': True,
            'message': 'Novedades obtenidas exitosamente',
            'novedades': [serializar_novedad(n) for n in novedades],
            'stats': {
                'total': Novedad.objects.count(),
                'pendientes': Novedad.objects.filter(estado='Pendiente').count(),
                'enProceso': Novedad.objects.filter(estado='En proceso').count(),
                'resueltas': Novedad.objects.filter(estado='Resuelto').count(),
            }
        }
        return JsonResponse(data)

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error al obtener novedades: {str(e)}'
        }, status=500)


# API - CREAR (sin forms.py)

@csrf_exempt
@require_http_methods(["POST"])
def api_crear_novedad(request):
    try:
        data = _extraer_payload_request(request)

        titulo = (data.get('titulo') or '').strip()
        descripcion = (data.get('descripcion') or '').strip()
        tipo = (data.get('tipo') or '').strip()
        id_instructor = data.get('id_instructor')
        id_ficha = data.get('id_ficha')

        if not id_instructor or not titulo or not descripcion or not tipo:
            return JsonResponse({
                'success': False,
                'message': 'Faltan campos obligatorios: id_instructor, titulo, descripcion, tipo'
            }, status=400)

        coordinador = obtener_coordinador_actual(request)
        if not coordinador:
            return JsonResponse({
                'success': False,
                'message': 'No se encontro un coordinador valido'
            }, status=400)

        instructor = get_object_or_404(Usuarios, pk=id_instructor)

        ficha = None
        if id_ficha:
            ficha = get_object_or_404(Ficha, pk=id_ficha)

        fecha_str = data.get('fecha')
        fecha = datetime.now().date()
        if fecha_str:
            try:
                fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
            except ValueError:
                fecha = datetime.now().date()

        archivo_guardado = _guardar_archivo_adjunto(request)
        archivo_texto = ((data.get('archivo_adjunto') or data.get('archivo') or '').strip() or None)

        novedad = Novedad(
            id_coordinador=coordinador,
            id_instructor=instructor,
            id_ficha=ficha,
            titulo=titulo,
            descripcion=descripcion,
            tipo=tipo,
            estado=(data.get('estado') or 'Pendiente').strip() or 'Pendiente',
            respuesta=(data.get('respuesta') or '').strip() or None,
            respuesta_instructor=(data.get('respuesta_instructor') or '').strip() or None,
            archivo_adjunto=archivo_guardado or archivo_texto,
            fecha=fecha,
        )
        novedad.save()

        return JsonResponse({
            'success': True,
            'message': 'Novedad creada exitosamente',
            'novedad': serializar_novedad(novedad)
        }, status=201)

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error al crear la novedad: {str(e)}'
        }, status=500)


# API - ACTUALIZAR (sin forms.py)

@csrf_exempt
@require_http_methods(["PUT", "POST"])
def api_actualizar_novedad(request, pk):
    novedad = get_object_or_404(Novedad, pk=pk)

    try:
        data = _extraer_payload_request(request)

        titulo = (data.get('titulo') or '').strip()
        descripcion = (data.get('descripcion') or '').strip()
        tipo = (data.get('tipo') or '').strip()
        id_instructor = data.get('id_instructor')
        id_ficha = data.get('id_ficha')

        if not id_instructor or not titulo or not descripcion or not tipo:
            return JsonResponse({
                'success': False,
                'message': 'Faltan campos obligatorios: id_instructor, titulo, descripcion, tipo'
            }, status=400)

        novedad.id_instructor = get_object_or_404(Usuarios, pk=id_instructor)

        if id_ficha:
            novedad.id_ficha = get_object_or_404(Ficha, pk=id_ficha)
        else:
            novedad.id_ficha = None

        fecha_str = data.get('fecha')
        if fecha_str:
            try:
                novedad.fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date()
            except ValueError:
                pass
        elif not novedad.fecha:
            novedad.fecha = datetime.now().date()

        novedad.titulo = titulo
        novedad.descripcion = descripcion
        novedad.tipo = tipo
        novedad.estado = (data.get('estado') or 'Pendiente').strip() or 'Pendiente'
        novedad.respuesta = (data.get('respuesta') or '').strip() or None
        novedad.respuesta_instructor = (data.get('respuesta_instructor') or '').strip() or None

        archivo_guardado = _guardar_archivo_adjunto(request)
        archivo_texto = ((data.get('archivo_adjunto') or data.get('archivo') or '').strip() or None)
        if archivo_guardado:
            novedad.archivo_adjunto = archivo_guardado
        elif archivo_texto is not None:
            novedad.archivo_adjunto = archivo_texto

        novedad.save()

        return JsonResponse({
            'success': True,
            'message': 'Novedad actualizada exitosamente',
            'novedad': serializar_novedad(novedad)
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error al actualizar la novedad: {str(e)}'
        }, status=500)


# API - ELIMINAR

@csrf_exempt
@require_http_methods(["DELETE"])
def api_eliminar_novedad(request, pk):
    novedad = get_object_or_404(Novedad, pk=pk)
    try:
        titulo = novedad.titulo or ''
        novedad.delete()
        return JsonResponse({
            'success': True,
            'message': f'Novedad "{titulo}" eliminada exitosamente'
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error al eliminar la novedad: {str(e)}'
        }, status=400)


# API - DETALLE (PUT / DELETE)

@csrf_exempt
@require_http_methods(["PUT", "POST", "DELETE"])
def api_novedad_detalle(request, pk):
    if request.method in ('PUT', 'POST'):
        return api_actualizar_novedad(request, pk)
    return api_eliminar_novedad(request, pk)


# API - LISTAR FICHAS

@require_http_methods(["GET"])
def api_listar_fichas(request):
    try:
        fichas = Ficha.objects.select_related('id_programa').filter(
            estado__in=['Activo', 'Activa']
        ).order_by('numeroficha')

        data = []
        for f in fichas:
            data.append({
                'id': f.id_ficha,
                'numero': f.numeroficha or f.numero_ficha or '',
                'programa': f.id_programa.nombre_programa if f.id_programa else '',
            })

        return JsonResponse({
            'success': True,
            'message': 'Fichas obtenidas exitosamente',
            'fichas': data
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error al obtener fichas: {str(e)}'
        }, status=500)


# API - LISTAR INSTRUCTORES

@require_http_methods(["GET"])
def api_listar_instructores(request):
    try:
        instructores = Usuarios.objects.filter(
            Q(estado='Activo') | Q(estado='Activa') | Q(estado__isnull=True)
        ).order_by('nombre', 'apellido')

        data = []
        for i in instructores:
            data.append({
                'id': i.id_usuario,
                'nombre': f"{i.nombre or ''} {i.apellido or ''}".strip(),
                'cedula': i.cedula or '',
            })

        return JsonResponse({
            'success': True,
            'message': 'Instructores obtenidos exitosamente',
            'instructores': data
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': f'Error al obtener instructores: {str(e)}'
        }, status=500)


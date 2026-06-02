import logging

from django.contrib import messages
from django.conf import settings
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.core import signing
from django.core.mail import send_mail
from django.db.models import Count, Max, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import (
    InformeGeneralMensualForm,
    Parte1PlanificacionForm,
    Parte2InformePosteriorForm,
    RegistroUsuarioForm,
)
from .models import Coordinacion, Direccion, InformeGeneralMensual, Institucion, Mes, Parte1Planificacion, Parte2InformePosterior


APPROVAL_SIGNER_SALT = "informes.aprobacion_usuario"
logger = logging.getLogger(__name__)


def staff_required(view_func):
    return user_passes_test(lambda user: user.is_staff, login_url="login")(view_func)


def generar_token_aprobacion(user):
    signer = signing.TimestampSigner(salt=APPROVAL_SIGNER_SALT)
    return signer.sign(str(user.pk))


def dependencia_usuario(user):
    perfil = getattr(user, "perfil", None)
    if not perfil:
        return "Sin dependencia asignada"
    dependencia = perfil.dependencia
    return str(dependencia) if dependencia else "Sin dependencia asignada"


def enviar_mail_aprobacion_usuario(request, user):
    if not settings.USER_APPROVAL_RECIPIENTS:
        return False

    token = generar_token_aprobacion(user)
    url = request.build_absolute_uri(
        reverse("informes:aprobar_usuario", args=[user.pk, token])
    )
    nombre = user.get_full_name() or "-"
    email = user.email or "-"
    mensaje = (
        "Se registro un nuevo usuario pendiente de aprobacion.\n\n"
        f"Usuario: {user.username}\n"
        f"Nombre: {nombre}\n"
        f"Email: {email}\n"
        f"Dependencia: {dependencia_usuario(user)}\n\n"
        "Para aprobarlo, ingresa con un usuario administrador y abri este enlace:\n"
        f"{url}\n"
    )
    send_mail(
        "Nuevo usuario pendiente de aprobacion",
        mensaje,
        settings.DEFAULT_FROM_EMAIL,
        settings.USER_APPROVAL_RECIPIENTS,
        fail_silently=False,
    )
    return True


def usuarios_en_alcance(user):
    alcance = Q(pk=user.pk)
    perfil = getattr(user, "perfil", None)
    if not perfil:
        return alcance
    if perfil.ministerio_id:
        alcance |= Q(perfil__ministerio=perfil.ministerio)
        alcance |= Q(perfil__secretaria__ministerio=perfil.ministerio)
        alcance |= Q(perfil__direccion__secretaria__ministerio=perfil.ministerio)
        alcance |= Q(perfil__coordinacion__secretaria__ministerio=perfil.ministerio)
        alcance |= Q(perfil__institucion__secretaria__ministerio=perfil.ministerio)
    elif perfil.secretaria_id:
        alcance |= Q(perfil__secretaria=perfil.secretaria)
        alcance |= Q(perfil__direccion__secretaria=perfil.secretaria)
        alcance |= Q(perfil__coordinacion__secretaria=perfil.secretaria)
        alcance |= Q(perfil__institucion__secretaria=perfil.secretaria)
    elif perfil.direccion_id:
        alcance |= Q(perfil__direccion=perfil.direccion)
        alcance |= Q(perfil__coordinacion__direccion=perfil.direccion)
        alcance |= Q(perfil__institucion__direccion=perfil.direccion)
    elif perfil.coordinacion_id:
        alcance |= Q(perfil__coordinacion=perfil.coordinacion)
        alcance |= Q(perfil__institucion__coordinacion=perfil.coordinacion)
    return alcance


def informes_visibles(user):
    informes = InformeGeneralMensual.objects.all()
    if user.is_superuser:
        return informes
    return informes.filter(usuario_creador__in=User.objects.filter(usuarios_en_alcance(user)))


def partes_visibles(informe, user):
    partes_1 = informe.partes_1.all()
    partes_2 = informe.partes_2.all()
    if not user.is_superuser:
        usuarios = User.objects.filter(usuarios_en_alcance(user))
        partes_1 = partes_1.filter(usuario_creador__in=usuarios)
        partes_2 = partes_2.filter(usuario_creador__in=usuarios)
    return partes_1, partes_2


def periodo_seleccionado(request):
    hoy = timezone.localdate()
    mes = hoy.month
    anio = hoy.year
    try:
        mes = int(request.GET.get("mes", mes))
    except (TypeError, ValueError):
        mes = hoy.month
    try:
        anio = int(request.GET.get("anio", anio))
    except (TypeError, ValueError):
        anio = hoy.year
    if mes not in Mes.values:
        mes = hoy.month
    return mes, anio


def opciones_periodo(informes_base, mes_seleccionado, anio_seleccionado):
    anios_existentes = informes_base.values_list("anio", flat=True).distinct()
    anios = sorted({timezone.localdate().year, anio_seleccionado, *anios_existentes}, reverse=True)
    meses = [
        {"valor": valor, "nombre": nombre, "seleccionado": valor == mes_seleccionado}
        for valor, nombre in Mes.choices
    ]
    anios = [
        {"valor": anio, "seleccionado": anio == anio_seleccionado}
        for anio in anios
    ]
    return meses, anios


def registro_usuario(request):
    if request.user.is_authenticated:
        return redirect("informes:inicio")
    if request.method == "POST":
        form = RegistroUsuarioForm(request.POST)
        if form.is_valid():
            user = form.save()
            try:
                mail_enviado = enviar_mail_aprobacion_usuario(request, user)
            except Exception:
                logger.exception("No se pudo enviar el email de aprobacion para el usuario %s.", user.username)
                mail_enviado = False
            if mail_enviado:
                messages.success(
                    request,
                    "Usuario registrado. Tu cuenta queda pendiente de aprobacion.",
                )
            else:
                messages.warning(
                    request,
                    "Usuario registrado y pendiente de aprobacion. No se pudo enviar el email de aviso.",
                )
            return redirect("login")
    else:
        form = RegistroUsuarioForm()
    jerarquia = {
        "direcciones": [
            {"id": item.id, "secretaria_id": item.secretaria_id}
            for item in Direccion.objects.filter(activo=True)
        ],
        "coordinaciones": [
            {
                "id": item.id,
                "secretaria_id": item.secretaria_id,
                "direccion_id": item.direccion_id,
            }
            for item in Coordinacion.objects.filter(activo=True)
        ],
        "instituciones": [
            {
                "id": item.id,
                "secretaria_id": item.secretaria_id,
                "direccion_id": item.direccion_id,
                "coordinacion_id": item.coordinacion_id,
            }
            for item in Institucion.objects.filter(activo=True)
        ],
    }
    return render(request, "registration/registro.html", {"form": form, "jerarquia": jerarquia})


@staff_required
def aprobar_usuario(request, user_pk, token):
    user = get_object_or_404(User, pk=user_pk)
    signer = signing.TimestampSigner(salt=APPROVAL_SIGNER_SALT)
    try:
        firmado = signer.unsign(token, max_age=settings.USER_APPROVAL_TOKEN_MAX_AGE)
    except signing.SignatureExpired:
        messages.error(request, "El enlace de aprobacion vencio.")
        return redirect("informes:inicio")
    except signing.BadSignature:
        messages.error(request, "El enlace de aprobacion no es valido.")
        return redirect("informes:inicio")

    if firmado != str(user.pk):
        messages.error(request, "El enlace de aprobacion no corresponde al usuario.")
        return redirect("informes:inicio")

    if user.is_active:
        messages.info(request, f"El usuario {user.username} ya estaba activo.")
    else:
        user.is_active = True
        user.save(update_fields=["is_active"])
        messages.success(request, f"Usuario {user.username} aprobado correctamente.")
    return redirect("informes:inicio")


@login_required
def inicio(request):
    mes_seleccionado, anio_seleccionado = periodo_seleccionado(request)
    informes_base = informes_visibles(request.user)
    if request.user.is_superuser:
        informes = informes_base.filter(mes=mes_seleccionado, anio=anio_seleccionado).annotate(
            partes_1_visibles=Count("partes_1", distinct=True),
            partes_2_visibles=Count("partes_2", distinct=True),
        )
    else:
        usuarios = User.objects.filter(usuarios_en_alcance(request.user))
        informes = informes_base.filter(mes=mes_seleccionado, anio=anio_seleccionado).annotate(
            partes_1_visibles=Count(
                "partes_1",
                filter=Q(partes_1__usuario_creador__in=usuarios),
                distinct=True,
            ),
            partes_2_visibles=Count(
                "partes_2",
                filter=Q(partes_2__usuario_creador__in=usuarios),
                distinct=True,
            ),
        )
    meses, anios = opciones_periodo(informes_base, mes_seleccionado, anio_seleccionado)
    return render(
        request,
        "informes/inicio.html",
        {
            "informes": informes,
            "meses": meses,
            "anios": anios,
            "mes_seleccionado": mes_seleccionado,
            "anio_seleccionado": anio_seleccionado,
        },
    )


@login_required
def crear_informe(request):
    if request.method == "POST":
        form = InformeGeneralMensualForm(request.POST, user=request.user)
        if form.is_valid():
            informe = form.save()
            messages.success(request, "Informe general mensual creado.")
            return redirect("informes:detalle", pk=informe.pk)
    else:
        form = InformeGeneralMensualForm(user=request.user)
    return render(
        request,
        "informes/formulario.html",
        {"form": form, "titulo": "Nuevo informe general mensual"},
    )


@login_required
def detalle_informe(request, pk):
    informe = get_object_or_404(informes_visibles(request.user), pk=pk)
    partes_1, partes_2 = partes_visibles(informe, request.user)
    return render(
        request,
        "informes/detalle.html",
        {
            "informe": informe,
            "partes_1": partes_1,
            "partes_2": partes_2,
        },
    )


@login_required
def crear_parte1(request, informe_pk):
    informe = get_object_or_404(informes_visibles(request.user), pk=informe_pk)
    ultimo_numero = informe.partes_1.aggregate(Max("numero_interno"))["numero_interno__max"]
    numero_sugerido = (ultimo_numero or 0) + 1
    if request.method == "POST":
        form = Parte1PlanificacionForm(request.POST, informe=informe, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Parte 1 agregada al informe mensual.")
            return redirect("informes:detalle", pk=informe.pk)
    else:
        form = Parte1PlanificacionForm(informe=informe, user=request.user)
    return render(
        request,
        "informes/formulario_parte1.html",
        {
            "form": form,
            "titulo": f"PARTE 1 - SOLICITUD DE AUTORIZACION Nro {numero_sugerido}",
            "informe": informe,
            "numero_sugerido": numero_sugerido,
        },
    )


@login_required
def crear_parte2(request, informe_pk):
    informe = get_object_or_404(informes_visibles(request.user), pk=informe_pk)
    ultimo_numero = informe.partes_2.aggregate(Max("numero_interno"))["numero_interno__max"]
    numero_sugerido = (ultimo_numero or 0) + 1
    if request.method == "POST":
        form = Parte2InformePosteriorForm(request.POST, request.FILES, informe=informe, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Parte 2 agregada al informe mensual.")
            return redirect("informes:detalle", pk=informe.pk)
    else:
        form = Parte2InformePosteriorForm(informe=informe, user=request.user)
    mes_prev, anio_prev = informe.mes_anterior
    return render(
        request,
        "informes/formulario_parte2.html",
        {
            "form": form,
            "titulo": f"PARTE 2 - INFORME POSTERIOR Nro {numero_sugerido}",
            "informe": informe,
            "numero_sugerido": numero_sugerido,
            "mes_anterior_nombre": Mes(mes_prev).label,
            "anio_anterior": anio_prev,
        },
    )


@login_required
def exportar_informe(request, pk):
    informe = get_object_or_404(informes_visibles(request.user), pk=pk)
    partes_1, partes_2 = partes_visibles(informe, request.user)
    mes_prev, anio_prev = informe.mes_anterior
    return render(
        request,
        "informes/exportar.html",
        {
            "informe": informe,
            "partes_1": partes_1,
            "partes_2": partes_2,
            "mes_anterior_nombre": Mes(mes_prev).label,
            "anio_anterior": anio_prev,
        },
    )


@login_required
def exportar_mes_completo(request):
    if not request.user.is_superuser:
        raise Http404
    mes, anio = periodo_seleccionado(request)
    informes = InformeGeneralMensual.objects.filter(mes=mes, anio=anio)
    partes_1 = list(
        Parte1Planificacion.objects.filter(informe_general_mensual__in=informes)
        .select_related("informe_general_mensual", "usuario_creador")
        .order_by("informe_general_mensual__institucion", "numero_interno", "id")
    )
    partes_2 = list(
        Parte2InformePosterior.objects.filter(informe_general_mensual__in=informes)
        .select_related("informe_general_mensual", "usuario_creador", "parte1_referenciada")
        .prefetch_related("fotos", "documentos")
        .order_by("informe_general_mensual__institucion", "numero_interno", "id")
    )
    for numero, parte in enumerate(partes_1, start=1):
        parte.numero_exportacion = numero
    for numero, parte in enumerate(partes_2, start=1):
        parte.numero_exportacion = numero
    mes_prev, anio_prev = (Mes.DICIEMBRE, anio - 1) if mes == Mes.ENERO else (mes - 1, anio)
    return render(
        request,
        "informes/exportar_mes.html",
        {
            "informes": informes,
            "partes_1": partes_1,
            "partes_2": partes_2,
            "mes_nombre": Mes(mes).label,
            "mes": mes,
            "anio": anio,
            "mes_anterior_nombre": Mes(mes_prev).label,
            "anio_anterior": anio_prev,
        },
    )

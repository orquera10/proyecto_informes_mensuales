from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import (
    Coordinacion,
    Direccion,
    DocumentoParte2,
    FotoParte2,
    InformeGeneralMensual,
    Institucion,
    Ministerio,
    Parte1Planificacion,
    Parte2InformePosterior,
    PerfilUsuario,
    Secretaria,
)


class SecretariaInline(admin.TabularInline):
    model = Secretaria
    extra = 0
    fields = ("nombre", "activo")


class DireccionInline(admin.TabularInline):
    model = Direccion
    extra = 0
    fields = ("nombre", "activo")


class CoordinacionSecretariaInline(admin.TabularInline):
    model = Coordinacion
    fk_name = "secretaria"
    extra = 0
    fields = ("nombre", "direccion", "activo")
    autocomplete_fields = ("direccion",)


class CoordinacionDireccionInline(admin.TabularInline):
    model = Coordinacion
    fk_name = "direccion"
    extra = 0
    fields = ("nombre", "activo")


class InstitucionSecretariaInline(admin.TabularInline):
    model = Institucion
    fk_name = "secretaria"
    extra = 0
    fields = ("nombre", "direccion", "activo")
    autocomplete_fields = ("direccion",)
    verbose_name = "coordinacion / institucion"
    verbose_name_plural = "coordinaciones / instituciones"


class InstitucionDireccionInline(admin.TabularInline):
    model = Institucion
    fk_name = "direccion"
    extra = 0
    fields = ("nombre", "activo")
    verbose_name = "coordinacion / institucion"
    verbose_name_plural = "coordinaciones / instituciones"


class InstitucionCoordinacionInline(admin.TabularInline):
    model = Institucion
    fk_name = "coordinacion"
    extra = 0
    fields = ("nombre", "activo")
    verbose_name = "institucion"
    verbose_name_plural = "instituciones"


class PerfilUsuarioInline(admin.StackedInline):
    model = PerfilUsuario
    can_delete = False
    extra = 0
    fields = ("ministerio", "secretaria", "direccion", "coordinacion", "institucion", "cargo", "telefono")
    autocomplete_fields = ("ministerio", "secretaria", "direccion", "coordinacion", "institucion")


admin.site.unregister(User)


@admin.register(User)
class UsuarioAdmin(UserAdmin):
    inlines = (PerfilUsuarioInline,)
    list_display = ("username", "email", "first_name", "last_name", "is_superuser", "ambito_usuario", "dependencia_usuario")

    @admin.display(description="ambito")
    def ambito_usuario(self, obj):
        perfil = getattr(obj, "perfil", None)
        return perfil.ambito if perfil else "-"

    @admin.display(description="dependencia")
    def dependencia_usuario(self, obj):
        perfil = getattr(obj, "perfil", None)
        return perfil.dependencia if perfil else "-"


@admin.register(Ministerio)
class MinisterioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activo")
    list_filter = ("activo",)
    search_fields = ("nombre",)
    inlines = (SecretariaInline,)


@admin.register(Secretaria)
class SecretariaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "ministerio", "activo")
    list_filter = ("activo", "ministerio")
    search_fields = ("nombre", "ministerio__nombre")
    autocomplete_fields = ("ministerio",)
    inlines = (DireccionInline, CoordinacionSecretariaInline, InstitucionSecretariaInline)


@admin.register(Direccion)
class DireccionAdmin(admin.ModelAdmin):
    list_display = ("nombre",)
    list_filter = ("activo", "secretaria__ministerio", "secretaria")
    search_fields = ("nombre", "secretaria__nombre", "secretaria__ministerio__nombre")
    autocomplete_fields = ("secretaria",)
    inlines = (CoordinacionDireccionInline, InstitucionDireccionInline)

    @admin.display(description="ministerio")
    def ministerio(self, obj):
        return obj.secretaria.ministerio


@admin.register(Coordinacion)
class CoordinacionAdmin(admin.ModelAdmin):
    list_display = ("nombre", "direccion", "secretaria", "ministerio", "activo")
    list_filter = ("activo", "secretaria__ministerio", "secretaria", "direccion")
    search_fields = ("nombre", "direccion__nombre", "secretaria__nombre", "secretaria__ministerio__nombre")
    autocomplete_fields = ("secretaria", "direccion")
    inlines = (InstitucionCoordinacionInline,)

    @admin.display(description="ministerio")
    def ministerio(self, obj):
        return obj.ministerio


@admin.register(Institucion)
class InstitucionAdmin(admin.ModelAdmin):
    list_display = ("nombre", "coordinacion", "direccion", "secretaria", "ministerio", "activo")
    list_filter = ("activo", "coordinacion", "secretaria__ministerio", "secretaria", "direccion")
    search_fields = (
        "nombre",
        "coordinacion__nombre",
        "direccion__nombre",
        "secretaria__nombre",
        "secretaria__ministerio__nombre",
    )
    autocomplete_fields = ("coordinacion", "secretaria", "direccion")

    @admin.display(description="secretaria")
    def secretaria(self, obj):
        return obj.secretaria

    @admin.display(description="ministerio")
    def ministerio(self, obj):
        return obj.ministerio or "-"


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ("usuario", "ambito", "dependencia", "cargo", "telefono")
    list_filter = ("ministerio", "secretaria", "direccion", "coordinacion", "institucion")
    search_fields = (
        "usuario__username",
        "usuario__first_name",
        "usuario__last_name",
        "institucion__nombre",
        "coordinacion__nombre",
        "direccion__nombre",
        "secretaria__nombre",
        "ministerio__nombre",
    )
    autocomplete_fields = ("usuario", "ministerio", "secretaria", "direccion", "coordinacion", "institucion")

    @admin.display(description="ambito")
    def ambito(self, obj):
        return obj.ambito

    @admin.display(description="dependencia")
    def dependencia(self, obj):
        return obj.dependencia or "-"


class Parte1Inline(admin.TabularInline):
    model = Parte1Planificacion
    extra = 0
    fields = ("numero_interno", "usuario_creador", "actividad", "fecha_actividad", "lugar")
    readonly_fields = ("numero_interno",)


class Parte2Inline(admin.TabularInline):
    model = Parte2InformePosterior
    extra = 0
    fields = (
        "numero_interno",
        "usuario_creador",
        "parte1_referenciada",
        "sin_planificacion_asociada",
        "actividad_realizada",
        "fecha_ejecucion",
    )
    readonly_fields = ("numero_interno",)


class FotoParte2Inline(admin.TabularInline):
    model = FotoParte2
    extra = 0
    fields = ("imagen", "descripcion", "fecha_carga")
    readonly_fields = ("fecha_carga",)
    verbose_name = "foto del anexo fotografico"
    verbose_name_plural = "anexo fotografico"


class DocumentoParte2Inline(admin.TabularInline):
    model = DocumentoParte2
    extra = 0
    fields = ("archivo", "descripcion", "fecha_carga")
    readonly_fields = ("fecha_carga",)
    verbose_name = "documento adjunto"
    verbose_name_plural = "otros documentos adjuntos"


@admin.register(InformeGeneralMensual)
class InformeGeneralMensualAdmin(admin.ModelAdmin):
    list_display = ("nombre", "usuario_creador", "institucion", "coordinacion", "mes", "anio", "estado", "fecha_actualizacion")
    list_filter = ("anio", "mes", "estado", "usuario_creador", "institucion", "coordinacion")
    search_fields = ("nombre", "institucion", "coordinacion", "usuario_creador__username")
    inlines = (Parte1Inline, Parte2Inline)


@admin.register(Parte1Planificacion)
class Parte1PlanificacionAdmin(admin.ModelAdmin):
    list_display = (
        "informe_general_mensual",
        "usuario_creador",
        "numero_interno",
        "actividad",
        "mes_planificado",
        "anio_planificado",
    )
    list_filter = ("anio_planificado", "mes_planificado", "usuario_creador", "informe_general_mensual__institucion")
    search_fields = ("actividad", "responsables", "lugar")
    readonly_fields = ("numero_interno",)
    fieldsets = (
        ("Informe mensual", {"fields": ("informe_general_mensual", "usuario_creador", "numero_interno")}),
        ("1. Datos Generales", {"fields": ("mes_planificado", "anio_planificado", "responsables", "referente_politico")}),
        ("2. Datos de la Actividad", {"fields": ("actividad", "tipo_actividad", "nombre_programa")}),
        ("3. Fundamentacion y Objetivos", {"fields": ("fundamentacion", "objetivo_general", "resultados_esperados", "afectacion_no_intervencion", "objetivos")}),
        ("4. Actividades Planificadas", {"fields": ("actividades_planificadas",)}),
        ("5. Poblacion Destinataria", {"fields": ("poblacion_objetivo", "cobertura_estimada_anual", "poblacion_destinataria")}),
        ("6. Lugar y Fecha", {"fields": ("localidad", "institucion_espacio", "direccion_actividad", "fecha_descripcion", "fecha_actividad", "horario", "lugar")}),
        ("7. Impacto Esperado", {"fields": ("impacto_social_esperado", "indicadores_previstos", "impacto_esperado")}),
        ("8. Marco Legal", {"fields": ("derecho_garantizado", "marco_normativo", "marco_legal")}),
        ("9. Recursos Necesarios", {"fields": ("recursos_necesarios", "anexos")}),
    )


@admin.register(Parte2InformePosterior)
class Parte2InformePosteriorAdmin(admin.ModelAdmin):
    list_display = (
        "informe_general_mensual",
        "usuario_creador",
        "numero_interno",
        "actividad_realizada",
        "mes_ejecutado",
        "anio_ejecutado",
        "sin_planificacion_asociada",
    )
    list_filter = (
        "anio_ejecutado",
        "mes_ejecutado",
        "sin_planificacion_asociada",
        "usuario_creador",
        "informe_general_mensual__institucion",
    )
    search_fields = ("actividad_realizada", "responsables", "lugar")
    readonly_fields = ("numero_interno",)
    inlines = (FotoParte2Inline, DocumentoParte2Inline)
    fieldsets = (
        ("Informe mensual", {"fields": ("informe_general_mensual", "usuario_creador", "numero_interno")}),
        ("1. Referencia a la Planificacion Original", {"fields": ("parte1_referenciada", "sin_planificacion_asociada")}),
        ("2. Datos Generales", {"fields": ("mes_ejecutado", "anio_ejecutado", "fecha_ejecucion", "lugar", "responsables")}),
        ("3. Datos de la Actividad Realizada", {"fields": ("actividad_realizada",)}),
        ("4. Desarrollo del Informe Posterior", {"fields": ("desarrollo",)}),
        ("5. Resultados Obtenidos", {"fields": ("resultados",)}),
        ("6. Anexos y Documentacion", {"fields": ("listado_asistentes_archivo", "material_utilizado")}),
    )


@admin.register(FotoParte2)
class FotoParte2Admin(admin.ModelAdmin):
    list_display = ("parte2", "descripcion", "fecha_carga")
    search_fields = ("descripcion", "parte2__actividad_realizada")
    autocomplete_fields = ("parte2",)


@admin.register(DocumentoParte2)
class DocumentoParte2Admin(admin.ModelAdmin):
    list_display = ("parte2", "archivo", "descripcion", "fecha_carga")
    search_fields = ("descripcion", "archivo", "parte2__actividad_realizada")
    autocomplete_fields = ("parte2",)

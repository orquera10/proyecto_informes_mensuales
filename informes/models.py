from django.core.exceptions import ValidationError
from django.conf import settings
from django.db import models
from django.db.models import Max


class Mes(models.IntegerChoices):
    ENERO = 1, "Enero"
    FEBRERO = 2, "Febrero"
    MARZO = 3, "Marzo"
    ABRIL = 4, "Abril"
    MAYO = 5, "Mayo"
    JUNIO = 6, "Junio"
    JULIO = 7, "Julio"
    AGOSTO = 8, "Agosto"
    SEPTIEMBRE = 9, "Septiembre"
    OCTUBRE = 10, "Octubre"
    NOVIEMBRE = 11, "Noviembre"
    DICIEMBRE = 12, "Diciembre"


class EstadoInforme(models.TextChoices):
    BORRADOR = "borrador", "Borrador"
    EN_REVISION = "en_revision", "En revision"
    CERRADO = "cerrado", "Cerrado"


class CargoUsuario(models.TextChoices):
    DIRECTOR = "director", "Director/a"
    RESPONSABLE = "responsable", "Responsable"
    SECRETARIO = "secretario", "Secretario/a"
    COORDINADOR = "coordinador", "Coordinador/a"
    OTRO = "otro", "Otro"


def mes_anterior(mes, anio):
    if mes == Mes.ENERO:
        return Mes.DICIEMBRE, anio - 1
    return mes - 1, anio


class Ministerio(models.Model):
    nombre = models.CharField(max_length=180, unique=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "ministerio"
        verbose_name_plural = "ministerios"

    def __str__(self):
        return self.nombre


class Secretaria(models.Model):
    ministerio = models.ForeignKey(
        Ministerio,
        on_delete=models.PROTECT,
        related_name="secretarias",
    )
    nombre = models.CharField(max_length=180)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["ministerio__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["ministerio", "nombre"],
                name="secretaria_unica_por_ministerio",
            )
        ]
        verbose_name = "secretaria"
        verbose_name_plural = "secretarias"

    def __str__(self):
        return f"{self.nombre} - {self.ministerio}"


class Direccion(models.Model):
    secretaria = models.ForeignKey(
        Secretaria,
        on_delete=models.PROTECT,
        related_name="direcciones",
    )
    nombre = models.CharField(max_length=180)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["secretaria__ministerio__nombre", "secretaria__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["secretaria", "nombre"],
                name="direccion_unica_por_secretaria",
            )
        ]
        verbose_name = "direccion"
        verbose_name_plural = "direcciones"

    def __str__(self):
        return self.nombre


class Coordinacion(models.Model):
    secretaria = models.ForeignKey(
        Secretaria,
        on_delete=models.PROTECT,
        related_name="coordinaciones_directas",
    )
    direccion = models.ForeignKey(
        Direccion,
        on_delete=models.PROTECT,
        related_name="coordinaciones",
        blank=True,
        null=True,
    )
    nombre = models.CharField(max_length=180)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["secretaria__ministerio__nombre", "secretaria__nombre", "direccion__nombre", "nombre"]
        constraints = [
            models.UniqueConstraint(
                fields=["secretaria", "direccion", "nombre"],
                name="coordinacion_unica_por_secretaria_direccion",
            )
        ]
        verbose_name = "coordinacion"
        verbose_name_plural = "coordinaciones"

    @property
    def ministerio(self):
        return self.secretaria.ministerio

    def clean(self):
        if self.direccion_id and self.direccion.secretaria_id != self.secretaria_id:
            raise ValidationError("La direccion seleccionada debe pertenecer a la secretaria elegida.")

    def save(self, *args, **kwargs):
        if self.direccion_id and not self.secretaria_id:
            self.secretaria = self.direccion.secretaria
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Institucion(models.Model):
    coordinacion = models.ForeignKey(
        Coordinacion,
        on_delete=models.PROTECT,
        related_name="instituciones",
        blank=True,
        null=True,
    )
    secretaria = models.ForeignKey(
        Secretaria,
        on_delete=models.PROTECT,
        related_name="instituciones_directas",
        blank=True,
        null=True,
    )
    direccion = models.ForeignKey(
        Direccion,
        on_delete=models.PROTECT,
        related_name="instituciones",
        blank=True,
        null=True,
    )
    nombre = models.CharField(max_length=180)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = [
            "coordinacion__nombre",
            "secretaria__ministerio__nombre",
            "secretaria__nombre",
            "direccion__nombre",
            "nombre",
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["secretaria", "direccion", "nombre"],
                name="institucion_unica_por_secretaria_direccion",
            )
        ]
        verbose_name = "institucion"
        verbose_name_plural = "instituciones"

    @property
    def ministerio(self):
        return self.secretaria.ministerio if self.secretaria_id else None

    def clean(self):
        if self.coordinacion_id:
            if self.secretaria_id and self.secretaria_id != self.coordinacion.secretaria_id:
                raise ValidationError("La secretaria debe coincidir con la secretaria de la coordinacion.")
            if self.direccion_id and self.coordinacion.direccion_id and self.direccion_id != self.coordinacion.direccion_id:
                raise ValidationError("La direccion debe coincidir con la direccion de la coordinacion.")
        if self.direccion_id and self.secretaria_id and self.direccion.secretaria_id != self.secretaria_id:
            raise ValidationError("La direccion seleccionada debe pertenecer a la secretaria elegida.")
        if not self.coordinacion_id and not self.secretaria_id and not self.direccion_id:
            raise ValidationError("Seleccione una coordinacion o una secretaria. La direccion puede quedar vacia.")

    def save(self, *args, **kwargs):
        if self.coordinacion_id:
            self.secretaria = self.coordinacion.secretaria
            self.direccion = self.coordinacion.direccion
        if self.direccion_id and not self.secretaria_id:
            self.secretaria = self.direccion.secretaria
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class PerfilUsuario(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil",
    )
    institucion = models.ForeignKey(
        Institucion,
        on_delete=models.PROTECT,
        related_name="usuarios",
        blank=True,
        null=True,
    )
    coordinacion = models.ForeignKey(
        Coordinacion,
        on_delete=models.PROTECT,
        related_name="usuarios_directos",
        blank=True,
        null=True,
    )
    direccion = models.ForeignKey(
        Direccion,
        on_delete=models.PROTECT,
        related_name="usuarios_directos",
        blank=True,
        null=True,
    )
    secretaria = models.ForeignKey(
        Secretaria,
        on_delete=models.PROTECT,
        related_name="usuarios_directos",
        blank=True,
        null=True,
    )
    ministerio = models.ForeignKey(
        Ministerio,
        on_delete=models.PROTECT,
        related_name="usuarios_directos",
        blank=True,
        null=True,
    )
    telefono = models.CharField(max_length=80, blank=True)
    cargo = models.CharField(max_length=120, choices=CargoUsuario.choices, blank=True)

    class Meta:
        verbose_name = "perfil de usuario"
        verbose_name_plural = "perfiles de usuario"

    def __str__(self):
        return f"Perfil de {self.usuario}"

    def clean(self):
        dependencias = [
            self.institucion,
            self.coordinacion,
            self.direccion,
            self.secretaria,
            self.ministerio,
        ]
        cargadas = [dependencia for dependencia in dependencias if dependencia]
        if len(cargadas) > 1:
            raise ValidationError(
                "El usuario debe depender de un solo nivel: ministerio, secretaria, direccion o institucion."
            )

    @property
    def ambito(self):
        if self.institucion_id:
            return "Institucion"
        if self.coordinacion_id:
            return "Coordinacion"
        if self.direccion_id:
            return "Direccion"
        if self.secretaria_id:
            return "Secretaria"
        if self.ministerio_id:
            return "Ministerio"
        return "Sin asignar"

    @property
    def dependencia(self):
        return self.institucion or self.coordinacion or self.direccion or self.secretaria or self.ministerio


class InformeGeneralMensual(models.Model):
    usuario_creador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="informes_generales_creados",
        blank=True,
        null=True,
    )
    nombre = models.CharField(max_length=180, blank=True)
    mes = models.PositiveSmallIntegerField(choices=Mes.choices)
    anio = models.PositiveSmallIntegerField("año")
    institucion = models.CharField("institución", max_length=180)
    ministerio = models.CharField(max_length=180, default="Ministerio")
    secretaria = models.CharField("secretaría", max_length=180, blank=True)
    direccion = models.CharField("dirección", max_length=180, blank=True)
    coordinacion = models.CharField("coordinación", max_length=180, blank=True)
    estado = models.CharField(
        max_length=20,
        choices=EstadoInforme.choices,
        default=EstadoInforme.BORRADOR,
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-anio", "-mes", "institucion"]
        constraints = [
            models.UniqueConstraint(
                fields=["usuario_creador", "mes", "anio", "institucion"],
                name="informe_unico_por_usuario_mes_anio_institucion",
            )
        ]
        verbose_name = "informe general mensual"
        verbose_name_plural = "informes generales mensuales"

    def save(self, *args, **kwargs):
        if not self.nombre:
            mes_nombre = self.get_mes_display().lower()
            institucion = self.institucion.strip().lower().replace(" ", "_")
            self.nombre = f"informe_planificacion_{mes_nombre}_{self.anio}_{institucion}"
        super().save(*args, **kwargs)

    @property
    def mes_anterior(self):
        return mes_anterior(self.mes, self.anio)

    def __str__(self):
        return f"{self.nombre}"


class Parte1Planificacion(models.Model):
    informe_general_mensual = models.ForeignKey(
        InformeGeneralMensual,
        on_delete=models.CASCADE,
        related_name="partes_1",
    )
    usuario_creador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="partes1_creadas",
        blank=True,
        null=True,
    )
    numero_interno = models.PositiveIntegerField(blank=True, null=True)
    mes_planificado = models.PositiveSmallIntegerField(choices=Mes.choices)
    anio_planificado = models.PositiveSmallIntegerField("año planificado")
    actividad = models.CharField(max_length=220)
    fecha_actividad = models.DateField(blank=True, null=True)
    lugar = models.CharField(max_length=220, blank=True)
    responsables = models.CharField(max_length=220, blank=True)
    referente_politico = models.CharField(max_length=260, blank=True)
    tipo_actividad = models.CharField(max_length=180, blank=True)
    nombre_programa = models.CharField(max_length=260, blank=True)
    fundamentacion = models.TextField("fundamentacion", blank=True)
    objetivos = models.TextField(blank=True)
    objetivo_general = models.TextField(blank=True)
    resultados_esperados = models.TextField(blank=True)
    afectacion_no_intervencion = models.TextField(
        "a quién afecta / qué sucede si el Estado no interviene",
        blank=True,
    )
    actividades_planificadas = models.TextField(blank=True)
    poblacion_destinataria = models.TextField(blank=True)
    poblacion_objetivo = models.TextField(blank=True)
    cobertura_estimada_anual = models.TextField(blank=True)
    localidad = models.CharField(max_length=220, blank=True)
    institucion_espacio = models.CharField("institución / espacio", max_length=260, blank=True)
    direccion_actividad = models.CharField("dirección de la actividad", max_length=260, blank=True)
    fecha_descripcion = models.CharField("fecha descriptiva", max_length=220, blank=True)
    horario = models.CharField(max_length=160, blank=True)
    impacto_esperado = models.TextField(blank=True)
    impacto_social_esperado = models.TextField(blank=True)
    indicadores_previstos = models.TextField(blank=True)
    marco_legal = models.TextField(blank=True)
    derecho_garantizado = models.TextField(blank=True)
    marco_normativo = models.TextField(blank=True)
    recursos_necesarios = models.TextField(blank=True)
    descripcion = models.TextField("datos de planificación", blank=True)
    material_previsto = models.TextField(blank=True)
    anexos = models.TextField(blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["informe_general_mensual", "numero_interno", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["informe_general_mensual", "numero_interno"],
                name="parte1_numero_unico_por_informe",
            )
        ]
        verbose_name = "parte 1 - planificación"
        verbose_name_plural = "partes 1 - planificación"

    def clean(self):
        if self.informe_general_mensual_id:
            if self.mes_planificado != self.informe_general_mensual.mes:
                raise ValidationError(
                    "La Parte 1 debe incluirse en el informe del mes que se planifica."
                )
            if self.anio_planificado != self.informe_general_mensual.anio:
                raise ValidationError(
                    "El año planificado debe coincidir con el año del informe mensual."
                )

    def save(self, *args, **kwargs):
        if self.mes_planificado is None and self.informe_general_mensual_id:
            self.mes_planificado = self.informe_general_mensual.mes
        if self.anio_planificado is None and self.informe_general_mensual_id:
            self.anio_planificado = self.informe_general_mensual.anio
        self.full_clean()
        if not self.numero_interno:
            ultimo = Parte1Planificacion.objects.filter(
                informe_general_mensual=self.informe_general_mensual
            ).aggregate(Max("numero_interno"))["numero_interno__max"]
            self.numero_interno = (ultimo or 0) + 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Parte 1 N° {self.numero_interno} - {self.actividad}"


class Parte2InformePosterior(models.Model):
    informe_general_mensual = models.ForeignKey(
        InformeGeneralMensual,
        on_delete=models.CASCADE,
        related_name="partes_2",
    )
    usuario_creador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="partes2_creadas",
        blank=True,
        null=True,
    )
    numero_interno = models.PositiveIntegerField(blank=True, null=True)
    parte1_referenciada = models.ForeignKey(
        Parte1Planificacion,
        on_delete=models.SET_NULL,
        related_name="informes_posteriores",
        blank=True,
        null=True,
    )
    sin_planificacion_asociada = models.BooleanField(default=False)
    mes_ejecutado = models.PositiveSmallIntegerField(choices=Mes.choices)
    anio_ejecutado = models.PositiveSmallIntegerField("año ejecutado")
    actividad_realizada = models.CharField(max_length=220)
    fecha_ejecucion = models.DateField(blank=True, null=True)
    lugar = models.CharField(max_length=220, blank=True)
    responsables = models.CharField(max_length=220, blank=True)
    desarrollo = models.TextField("datos del informe posterior", blank=True)
    resultados = models.TextField(blank=True)
    asistentes = models.TextField(blank=True)
    listado_asistentes_archivo = models.FileField(
        upload_to="parte2/listados/%Y/%m/",
        blank=True,
        null=True,
    )
    material_utilizado = models.TextField(blank=True)
    anexo_fotografico = models.TextField(blank=True)
    otros_documentos = models.TextField(blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["informe_general_mensual", "numero_interno", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["informe_general_mensual", "numero_interno"],
                name="parte2_numero_unico_por_informe",
            )
        ]
        verbose_name = "parte 2 - informe posterior"
        verbose_name_plural = "partes 2 - informes posteriores"

    def clean(self):
        if self.informe_general_mensual_id:
            mes_prev, anio_prev = self.informe_general_mensual.mes_anterior
            if self.mes_ejecutado != mes_prev or self.anio_ejecutado != anio_prev:
                raise ValidationError(
                    "La Parte 2 del informe mensual debe corresponder al mes anterior ejecutado."
                )
        if self.parte1_referenciada_id:
            self.sin_planificacion_asociada = False
            if (
                self.parte1_referenciada.mes_planificado != self.mes_ejecutado
                or self.parte1_referenciada.anio_planificado != self.anio_ejecutado
            ):
                raise ValidationError(
                    "La Parte 1 referenciada debe pertenecer al mismo mes y año ejecutado."
                )
        elif not self.sin_planificacion_asociada:
            raise ValidationError(
                "Seleccione una Parte 1 previa o marque la Parte 2 como sin planificación asociada."
            )

    def save(self, *args, **kwargs):
        if self.mes_ejecutado is None and self.informe_general_mensual_id:
            self.mes_ejecutado, self.anio_ejecutado = self.informe_general_mensual.mes_anterior
        self.full_clean()
        if not self.numero_interno:
            ultimo = Parte2InformePosterior.objects.filter(
                informe_general_mensual=self.informe_general_mensual
            ).aggregate(Max("numero_interno"))["numero_interno__max"]
            self.numero_interno = (ultimo or 0) + 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Parte 2 N° {self.numero_interno} - {self.actividad_realizada}"


class FotoParte2(models.Model):
    parte2 = models.ForeignKey(
        Parte2InformePosterior,
        on_delete=models.CASCADE,
        related_name="fotos",
    )
    imagen = models.ImageField(upload_to="parte2/fotos/%Y/%m/")
    descripcion = models.CharField(max_length=220, blank=True)
    fecha_carga = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_carga", "id"]
        verbose_name = "foto de parte 2"
        verbose_name_plural = "fotos de parte 2"

    def __str__(self):
        return self.descripcion or f"Foto Parte 2 {self.parte2_id}"


class DocumentoParte2(models.Model):
    parte2 = models.ForeignKey(
        Parte2InformePosterior,
        on_delete=models.CASCADE,
        related_name="documentos",
    )
    archivo = models.FileField(upload_to="parte2/documentos/%Y/%m/")
    descripcion = models.CharField(max_length=220, blank=True)
    fecha_carga = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_carga", "id"]
        verbose_name = "documento adjunto de parte 2"
        verbose_name_plural = "documentos adjuntos de parte 2"

    def __str__(self):
        return self.descripcion or self.archivo.name

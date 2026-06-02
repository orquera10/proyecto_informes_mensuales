from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import (
    CargoUsuario,
    Coordinacion,
    Direccion,
    DocumentoParte2,
    FotoParte2,
    InformeGeneralMensual,
    Institucion,
    Parte1Planificacion,
    Parte2InformePosterior,
    PerfilUsuario,
    Secretaria,
)


class DateInput(forms.DateInput):
    input_type = "date"


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*", "multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_file_clean(file, initial) for file in data]
        return [single_file_clean(data, initial)] if data else []


class MultipleDocumentField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"multiple": True}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_file_clean(file, initial) for file in data]
        return [single_file_clean(data, initial)] if data else []


class InformeGeneralMensualForm(forms.ModelForm):
    class Meta:
        model = InformeGeneralMensual
        fields = [
            "mes",
            "anio",
            "institucion",
            "ministerio",
            "secretaria",
            "direccion",
            "coordinacion",
            "estado",
        ]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.datos_perfil = self._datos_institucionales_desde_usuario(user)
        bloquear_datos_perfil = any(self.datos_perfil.values())
        for field_name, value in self.datos_perfil.items():
            self.fields[field_name].initial = value
            if bloquear_datos_perfil:
                self.fields[field_name].disabled = True
                self.fields[field_name].help_text = "Autocompletado desde el perfil del usuario."

    def clean(self):
        cleaned_data = super().clean()
        for field_name, value in self.datos_perfil.items():
            if value:
                cleaned_data[field_name] = value
        return cleaned_data

    def save(self, commit=True):
        informe = super().save(commit=False)
        if self.user and self.user.is_authenticated:
            informe.usuario_creador = self.user
        if commit:
            informe.save()
        return informe

    def _datos_institucionales_desde_usuario(self, user):
        datos = {
            "ministerio": "",
            "secretaria": "",
            "direccion": "",
            "coordinacion": "",
            "institucion": "",
        }
        perfil = getattr(user, "perfil", None)
        if not perfil:
            return datos
        if perfil.institucion_id:
            institucion = perfil.institucion
            datos["institucion"] = institucion.nombre
            datos["coordinacion"] = institucion.coordinacion.nombre if institucion.coordinacion_id else ""
            datos["direccion"] = institucion.direccion.nombre if institucion.direccion_id else ""
            datos["secretaria"] = institucion.secretaria.nombre if institucion.secretaria_id else ""
            datos["ministerio"] = institucion.ministerio.nombre if institucion.ministerio else ""
        elif perfil.coordinacion_id:
            coordinacion = perfil.coordinacion
            datos["institucion"] = coordinacion.nombre
            datos["coordinacion"] = coordinacion.nombre
            datos["direccion"] = coordinacion.direccion.nombre if coordinacion.direccion_id else ""
            datos["secretaria"] = coordinacion.secretaria.nombre
            datos["ministerio"] = coordinacion.ministerio.nombre
        elif perfil.direccion_id:
            direccion = perfil.direccion
            datos["institucion"] = direccion.nombre
            datos["direccion"] = direccion.nombre
            datos["secretaria"] = direccion.secretaria.nombre
            datos["ministerio"] = direccion.secretaria.ministerio.nombre
        elif perfil.secretaria_id:
            secretaria = perfil.secretaria
            datos["institucion"] = secretaria.nombre
            datos["secretaria"] = secretaria.nombre
            datos["ministerio"] = secretaria.ministerio.nombre
        elif perfil.ministerio_id:
            datos["institucion"] = perfil.ministerio.nombre
            datos["ministerio"] = perfil.ministerio.nombre
        return datos


class RegistroUsuarioForm(UserCreationForm):
    email = forms.EmailField(required=False, label="Email")
    first_name = forms.CharField(required=False, label="Nombre")
    last_name = forms.CharField(required=False, label="Apellido")
    cargo = forms.ChoiceField(
        choices=[("", "---------"), *CargoUsuario.choices],
        required=False,
        label="Cargo",
    )
    secretaria = forms.ModelChoiceField(
        queryset=Secretaria.objects.none(),
        required=False,
        label="Secretaria",
    )
    direccion = forms.ModelChoiceField(
        queryset=Direccion.objects.none(),
        required=False,
        label="Direccion",
    )
    coordinacion = forms.ModelChoiceField(
        queryset=Coordinacion.objects.none(),
        required=False,
        label="Coordinacion",
    )
    institucion = forms.ModelChoiceField(
        queryset=Institucion.objects.none(),
        required=False,
        label="Institucion / Sede",
    )

    class Meta:
        model = User
        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "cargo",
            "secretaria",
            "direccion",
            "coordinacion",
            "institucion",
            "password1",
            "password2",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["secretaria"].queryset = Secretaria.objects.filter(
            activo=True
        ).select_related("ministerio")
        self.fields["direccion"].queryset = Direccion.objects.filter(
            activo=True
        ).select_related("secretaria__ministerio")
        self.fields["coordinacion"].queryset = Coordinacion.objects.filter(
            activo=True
        ).select_related("secretaria__ministerio", "direccion")
        self.fields["institucion"].queryset = Institucion.objects.filter(
            activo=True
        ).select_related("coordinacion", "secretaria__ministerio", "direccion")

    def clean(self):
        cleaned_data = super().clean()
        secretaria = cleaned_data.get("secretaria")
        direccion = cleaned_data.get("direccion")
        coordinacion = cleaned_data.get("coordinacion")
        institucion = cleaned_data.get("institucion")

        if direccion and secretaria and direccion.secretaria_id != secretaria.id:
            self.add_error("direccion", "La direccion no pertenece a la secretaria seleccionada.")
        if coordinacion and secretaria and coordinacion.secretaria_id != secretaria.id:
            self.add_error("coordinacion", "La coordinacion no pertenece a la secretaria seleccionada.")
        if coordinacion and direccion and coordinacion.direccion_id and coordinacion.direccion_id != direccion.id:
            self.add_error("coordinacion", "La coordinacion no pertenece a la direccion seleccionada.")
        if institucion and coordinacion and institucion.coordinacion_id and institucion.coordinacion_id != coordinacion.id:
            self.add_error("institucion", "La institucion/sede no pertenece a la coordinacion seleccionada.")
        if institucion and not coordinacion:
            if direccion and institucion.direccion_id and institucion.direccion_id != direccion.id:
                self.add_error("institucion", "La institucion/sede no pertenece a la direccion seleccionada.")
            if secretaria and institucion.secretaria_id and institucion.secretaria_id != secretaria.id:
                self.add_error("institucion", "La institucion/sede no pertenece a la secretaria seleccionada.")
        if not any([secretaria, direccion, coordinacion, institucion]):
            raise forms.ValidationError("Seleccione al menos una dependencia institucional.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_active = False
        if commit:
            user.save()
            self.save_m2m()
        secretaria = self.cleaned_data.get("secretaria")
        direccion = self.cleaned_data.get("direccion")
        coordinacion = self.cleaned_data.get("coordinacion")
        institucion = self.cleaned_data.get("institucion")
        cargo = self.cleaned_data.get("cargo")
        if commit:
            PerfilUsuario.objects.update_or_create(
                usuario=user,
                defaults={
                    "institucion": institucion,
                    "coordinacion": None if institucion else coordinacion,
                    "direccion": None if institucion or coordinacion else direccion,
                    "secretaria": None if institucion or coordinacion or direccion else secretaria,
                    "ministerio": None,
                    "cargo": cargo,
                },
            )
        return user


class Parte1PlanificacionForm(forms.ModelForm):
    class Meta:
        model = Parte1Planificacion
        fields = [
            "actividad",
            "fecha_actividad",
            "lugar",
            "responsables",
            "referente_politico",
            "tipo_actividad",
            "nombre_programa",
            "fundamentacion",
            "objetivos",
            "objetivo_general",
            "resultados_esperados",
            "afectacion_no_intervencion",
            "actividades_planificadas",
            "poblacion_destinataria",
            "poblacion_objetivo",
            "cobertura_estimada_anual",
            "localidad",
            "institucion_espacio",
            "direccion_actividad",
            "fecha_descripcion",
            "horario",
            "impacto_esperado",
            "impacto_social_esperado",
            "indicadores_previstos",
            "marco_legal",
            "derecho_garantizado",
            "marco_normativo",
            "recursos_necesarios",
            "anexos",
        ]
        widgets = {"fecha_actividad": DateInput()}
        labels = {
            "actividad": "Nombre de la actividad",
            "fecha_actividad": "Fecha prevista",
            "lugar": "Lugar de realizacion",
            "responsables": "Responsables",
            "referente_politico": "Referente politico",
            "tipo_actividad": "Tipo de actividad",
            "nombre_programa": "Nombre del programa",
            "fundamentacion": "Fundamentacion",
            "objetivos": "Objetivos",
            "objetivo_general": "Objetivo general",
            "resultados_esperados": "Resultados esperados",
            "afectacion_no_intervencion": "A quien afecta / Que sucede si el Estado no interviene",
            "actividades_planificadas": "Actividades planificadas",
            "poblacion_destinataria": "Poblacion destinataria",
            "poblacion_objetivo": "Poblacion objetivo",
            "cobertura_estimada_anual": "Cobertura estimada anual",
            "localidad": "Localidad",
            "institucion_espacio": "Institucion / Espacio",
            "direccion_actividad": "Direccion",
            "fecha_descripcion": "Fecha",
            "horario": "Horario",
            "impacto_esperado": "Impacto esperado",
            "impacto_social_esperado": "Impacto social esperado",
            "indicadores_previstos": "Indicadores previstos",
            "marco_legal": "Marco legal",
            "derecho_garantizado": "Derecho que se garantiza",
            "marco_normativo": "Marco normativo",
            "recursos_necesarios": "Recursos necesarios",
            "anexos": "Anexos",
        }

    def __init__(self, *args, informe=None, user=None, **kwargs):
        self.informe = informe
        self.user = user
        super().__init__(*args, **kwargs)

    def save(self, commit=True):
        parte = super().save(commit=False)
        parte.informe_general_mensual = self.informe
        if self.user and self.user.is_authenticated:
            parte.usuario_creador = self.user
        parte.mes_planificado = self.informe.mes
        parte.anio_planificado = self.informe.anio
        if commit:
            parte.save()
        return parte


class Parte2InformePosteriorForm(forms.ModelForm):
    fotos = MultipleImageField(
        required=False,
        label="Anexo fotografico",
        help_text="Puede seleccionar una o varias fotos.",
    )
    documentos_adjuntos = MultipleDocumentField(
        required=False,
        label="Otros documentos adjuntos",
        help_text="Puede seleccionar uno o varios documentos.",
    )

    class Meta:
        model = Parte2InformePosterior
        fields = [
            "parte1_referenciada",
            "sin_planificacion_asociada",
            "actividad_realizada",
            "fecha_ejecucion",
            "lugar",
            "responsables",
            "desarrollo",
            "resultados",
            "listado_asistentes_archivo",
            "material_utilizado",
            "documentos_adjuntos",
            "fotos",
        ]
        widgets = {"fecha_ejecucion": DateInput()}
        labels = {
            "parte1_referenciada": "Parte 1 referenciada",
            "sin_planificacion_asociada": "Sin planificacion asociada",
            "actividad_realizada": "Actividad realizada",
            "fecha_ejecucion": "Fecha de ejecucion",
            "lugar": "Lugar de realizacion",
            "responsables": "Responsables",
            "desarrollo": "Desarrollo de la actividad",
            "resultados": "Resultados obtenidos",
            "listado_asistentes_archivo": "Archivo de listado de asistentes",
            "material_utilizado": "Material utilizado",
        }

    def __init__(self, *args, informe=None, user=None, **kwargs):
        self.informe = informe
        self.user = user
        super().__init__(*args, **kwargs)
        mes_prev, anio_prev = informe.mes_anterior
        queryset = Parte1Planificacion.objects.filter(
            informe_general_mensual__institucion=informe.institucion,
            mes_planificado=mes_prev,
            anio_planificado=anio_prev,
        )
        if user and user.is_authenticated:
            queryset = queryset.filter(usuario_creador=user)
        self.fields["parte1_referenciada"].queryset = queryset.order_by("numero_interno", "actividad")
        self.fields[
            "parte1_referenciada"
        ].help_text = "Se sugieren automaticamente las Parte 1 del mes anterior."

    def clean(self):
        cleaned_data = super().clean()
        parte1 = cleaned_data.get("parte1_referenciada")
        sin_planificacion = cleaned_data.get("sin_planificacion_asociada")
        if parte1 and sin_planificacion:
            cleaned_data["sin_planificacion_asociada"] = False
        return cleaned_data

    def save(self, commit=True):
        parte = super().save(commit=False)
        parte.informe_general_mensual = self.informe
        if self.user and self.user.is_authenticated:
            parte.usuario_creador = self.user
        parte.mes_ejecutado, parte.anio_ejecutado = self.informe.mes_anterior
        if commit:
            parte.save()
            for imagen in self.cleaned_data.get("fotos", []):
                FotoParte2.objects.create(parte2=parte, imagen=imagen)
            for archivo in self.cleaned_data.get("documentos_adjuntos", []):
                DocumentoParte2.objects.create(parte2=parte, archivo=archivo)
        return parte

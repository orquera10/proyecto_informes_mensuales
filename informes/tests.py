from datetime import date
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (
    Coordinacion,
    Direccion,
    InformeGeneralMensual,
    Institucion,
    Mes,
    Ministerio,
    Parte1Planificacion,
    Parte2InformePosterior,
    PerfilUsuario,
    Secretaria,
)
from .forms import InformeGeneralMensualForm, Parte1PlanificacionForm, Parte2InformePosteriorForm
from .views import generar_token_aprobacion


class InformeGeneralMensualTests(TestCase):
    def test_registro_crea_usuario_inactivo_y_envia_mail_de_aprobacion(self):
        ministerio = Ministerio.objects.create(nombre="Ministerio")
        secretaria = Secretaria.objects.create(nombre="Secretaria", ministerio=ministerio)

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            USER_APPROVAL_RECIPIENTS=["admin@example.com"],
        ):
            response = self.client.post(
                reverse("informes:registro"),
                {
                    "username": "nuevo_usuario",
                    "first_name": "Nuevo",
                    "last_name": "Usuario",
                    "email": "nuevo@example.com",
                    "cargo": "responsable",
                    "secretaria": secretaria.pk,
                    "direccion": "",
                    "coordinacion": "",
                    "institucion": "",
                    "password1": "ClaveSegura12345",
                    "password2": "ClaveSegura12345",
                },
            )

        User = get_user_model()
        user = User.objects.get(username="nuevo_usuario")

        self.assertRedirects(response, reverse("login"))
        self.assertFalse(user.is_active)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Nuevo usuario pendiente de aprobacion", mail.outbox[0].subject)
        self.assertIn("nuevo_usuario", mail.outbox[0].body)
        self.assertIn("admin@example.com", mail.outbox[0].to)
        self.assertFalse(self.client.login(username="nuevo_usuario", password="ClaveSegura12345"))

    def test_staff_puede_aprobar_usuario_con_token(self):
        User = get_user_model()
        User.objects.create_superuser(username="admin_test", password="Clave12345")
        user = User.objects.create_user(
            username="pendiente_test",
            password="ClaveSegura12345",
            is_active=False,
        )
        token = generar_token_aprobacion(user)

        self.client.login(username="admin_test", password="Clave12345")
        response = self.client.get(reverse("informes:aprobar_usuario", args=[user.pk, token]))
        user.refresh_from_db()

        self.assertRedirects(response, reverse("informes:inicio"))
        self.assertTrue(user.is_active)

    def test_numeracion_independiente_por_informe_y_tipo_de_parte(self):
        abril = InformeGeneralMensual.objects.create(
            mes=Mes.ABRIL,
            anio=2026,
            institucion="Escuela 1",
        )
        mayo = InformeGeneralMensual.objects.create(
            mes=Mes.MAYO,
            anio=2026,
            institucion="Escuela 1",
        )
        plan_abril = Parte1Planificacion.objects.create(
            informe_general_mensual=abril,
            mes_planificado=Mes.ABRIL,
            anio_planificado=2026,
            actividad="Actividad abril",
        )
        plan_mayo_1 = Parte1Planificacion.objects.create(
            informe_general_mensual=mayo,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Primera actividad mayo",
        )
        plan_mayo_2 = Parte1Planificacion.objects.create(
            informe_general_mensual=mayo,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Segunda actividad mayo",
        )
        posterior = Parte2InformePosterior.objects.create(
            informe_general_mensual=mayo,
            parte1_referenciada=plan_abril,
            mes_ejecutado=Mes.ABRIL,
            anio_ejecutado=2026,
            actividad_realizada="Informe actividad abril",
        )

        self.assertEqual(plan_mayo_1.numero_interno, 1)
        self.assertEqual(plan_mayo_2.numero_interno, 2)
        self.assertEqual(posterior.numero_interno, 1)
        self.assertEqual(posterior.parte1_referenciada, plan_abril)

    def test_parte2_permite_sin_planificacion_asociada(self):
        mayo = InformeGeneralMensual.objects.create(
            mes=Mes.MAYO,
            anio=2026,
            institucion="Escuela 1",
        )
        posterior = Parte2InformePosterior.objects.create(
            informe_general_mensual=mayo,
            sin_planificacion_asociada=True,
            mes_ejecutado=Mes.ABRIL,
            anio_ejecutado=2026,
            actividad_realizada="Actividad no planificada",
        )

        self.assertEqual(posterior.numero_interno, 1)
        self.assertIsNone(posterior.parte1_referenciada)

    def test_parte2_rechaza_mes_ejecutado_que_no_es_anterior_al_informe(self):
        mayo = InformeGeneralMensual.objects.create(
            mes=Mes.MAYO,
            anio=2026,
            institucion="Escuela 1",
        )
        with self.assertRaises(ValidationError):
            Parte2InformePosterior.objects.create(
                informe_general_mensual=mayo,
                sin_planificacion_asociada=True,
                mes_ejecutado=Mes.MAYO,
                anio_ejecutado=2026,
                actividad_realizada="Mes incorrecto",
            )

    def test_perfil_usuario_permite_una_sola_dependencia(self):
        from django.contrib.auth import get_user_model

        ministerio = Ministerio.objects.create(nombre="Ministerio")
        secretaria = Secretaria.objects.create(nombre="Secretaria", ministerio=ministerio)
        direccion = Direccion.objects.create(nombre="Direccion", secretaria=secretaria)
        coordinacion = Coordinacion.objects.create(nombre="Coordinacion", secretaria=secretaria, direccion=direccion)
        institucion = Institucion.objects.create(nombre="Institucion", coordinacion=coordinacion)
        usuario = get_user_model().objects.create_user(username="usuario")
        perfil = PerfilUsuario.objects.get(usuario=usuario)
        perfil.secretaria = secretaria
        perfil.institucion = institucion

        with self.assertRaises(ValidationError):
            perfil.full_clean()

    def test_institucion_puede_depender_de_coordinacion(self):
        ministerio = Ministerio.objects.create(nombre="Ministerio")
        secretaria = Secretaria.objects.create(nombre="Secretaria", ministerio=ministerio)
        direccion = Direccion.objects.create(nombre="Direccion", secretaria=secretaria)
        coordinacion = Coordinacion.objects.create(
            nombre="Coordinacion",
            secretaria=secretaria,
            direccion=direccion,
        )
        institucion = Institucion.objects.create(nombre="Institucion", coordinacion=coordinacion)

        self.assertEqual(institucion.coordinacion, coordinacion)
        self.assertEqual(institucion.secretaria, secretaria)
        self.assertEqual(institucion.direccion, direccion)

    def test_formularios_soportan_coordinacion_y_nuevo_formato_parte1(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        ministerio = Ministerio.objects.create(nombre="Ministerio")
        secretaria = Secretaria.objects.create(nombre="Secretaria", ministerio=ministerio)
        direccion = Direccion.objects.create(nombre="Direccion", secretaria=secretaria)
        coordinacion = Coordinacion.objects.create(nombre="Coordinacion", secretaria=secretaria, direccion=direccion)
        usuario = User.objects.create_user(username="usuario_form")
        perfil = PerfilUsuario.objects.get(usuario=usuario)
        perfil.coordinacion = coordinacion
        perfil.save()
        usuario.refresh_from_db()

        informe_form = InformeGeneralMensualForm(user=usuario)
        parte1_form = Parte1PlanificacionForm()

        self.assertEqual(informe_form.fields["coordinacion"].initial, "Coordinacion")
        self.assertIn("referente_politico", parte1_form.fields)
        self.assertIn("tipo_actividad", parte1_form.fields)
        self.assertIn("objetivo_general", parte1_form.fields)
        self.assertIn("afectacion_no_intervencion", parte1_form.fields)
        self.assertIn("derecho_garantizado", parte1_form.fields)

    def test_parte2_solo_sugiere_parte1_del_mismo_usuario(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        usuario = User.objects.create_user(username="usuario_a")
        otro_usuario = User.objects.create_user(username="usuario_b")
        abril = InformeGeneralMensual.objects.create(
            mes=Mes.ABRIL,
            anio=2026,
            institucion="Escuela 1",
        )
        mayo = InformeGeneralMensual.objects.create(
            mes=Mes.MAYO,
            anio=2026,
            institucion="Escuela 1",
        )
        propia = Parte1Planificacion.objects.create(
            informe_general_mensual=abril,
            usuario_creador=usuario,
            mes_planificado=Mes.ABRIL,
            anio_planificado=2026,
            actividad="Propia",
        )
        ajena = Parte1Planificacion.objects.create(
            informe_general_mensual=abril,
            usuario_creador=otro_usuario,
            mes_planificado=Mes.ABRIL,
            anio_planificado=2026,
            actividad="Ajena",
        )

        form = Parte2InformePosteriorForm(informe=mayo, user=usuario)

        self.assertIn(propia, form.fields["parte1_referenciada"].queryset)
        self.assertNotIn(ajena, form.fields["parte1_referenciada"].queryset)

    def test_detalle_no_muestra_partes_de_otro_usuario(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        dario = User.objects.create_user(username="dario_test", password="Clave12345")
        mario = User.objects.create_user(username="mario_test", password="Clave12345")
        informe = InformeGeneralMensual.objects.create(
            usuario_creador=mario,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Escuela 1",
        )
        Parte1Planificacion.objects.create(
            informe_general_mensual=informe,
            usuario_creador=dario,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Actividad de Dario",
        )
        Parte1Planificacion.objects.create(
            informe_general_mensual=informe,
            usuario_creador=mario,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Actividad de Mario",
        )

        self.client.login(username="mario_test", password="Clave12345")
        response = self.client.get(f"/informes/{informe.pk}/")

        self.assertContains(response, "Actividad de Mario")
        self.assertNotContains(response, "Actividad de Dario")

    def test_inicio_cuenta_solo_partes_del_usuario_actual(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        dario = User.objects.create_user(username="dario_test", password="Clave12345")
        mario = User.objects.create_user(username="mario_test", password="Clave12345")
        informe = InformeGeneralMensual.objects.create(
            usuario_creador=mario,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Escuela 1",
        )
        Parte1Planificacion.objects.create(
            informe_general_mensual=informe,
            usuario_creador=dario,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Actividad de Dario",
        )
        Parte1Planificacion.objects.create(
            informe_general_mensual=informe,
            usuario_creador=mario,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Actividad de Mario",
        )

        self.client.login(username="mario_test", password="Clave12345")
        response = self.client.get("/")

        self.assertContains(response, "1 Parte 1")
        self.assertNotContains(response, "2 Parte 1")

    def test_usuario_normal_no_ve_informes_generales_de_otro_usuario(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        dario = User.objects.create_user(username="dario_test", password="Clave12345")
        mario = User.objects.create_user(username="mario_test", password="Clave12345")
        informe_dario = InformeGeneralMensual.objects.create(
            usuario_creador=dario,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Institucion Dario",
        )
        InformeGeneralMensual.objects.create(
            usuario_creador=mario,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Institucion Mario",
        )

        self.client.login(username="mario_test", password="Clave12345")
        response = self.client.get("/?mes=5&anio=2026")

        self.assertContains(response, "Institucion Mario")
        self.assertNotContains(response, "Institucion Dario")
        self.assertEqual(self.client.get(f"/informes/{informe_dario.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/informes/{informe_dario.pk}/exportar/").status_code, 404)
        self.assertEqual(self.client.get(f"/informes/{informe_dario.pk}/parte-1/nueva/").status_code, 404)
        self.assertEqual(self.client.get(f"/informes/{informe_dario.pk}/parte-2/nueva/").status_code, 404)

    def test_superusuario_ve_todos_los_informes_generales(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        dario = User.objects.create_user(username="dario_test", password="Clave12345")
        admin = User.objects.create_superuser(username="admin_test", password="Clave12345")
        informe = InformeGeneralMensual.objects.create(
            usuario_creador=dario,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Institucion Dario",
        )

        self.client.login(username="admin_test", password="Clave12345")
        response = self.client.get("/?mes=5&anio=2026")

        self.assertContains(response, "Institucion Dario")
        self.assertEqual(self.client.get(f"/informes/{informe.pk}/").status_code, 200)

    def test_director_ve_informes_de_coordinaciones_e_instituciones_de_su_direccion(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        ministerio = Ministerio.objects.create(nombre="Ministerio")
        secretaria = Secretaria.objects.create(nombre="Secretaria", ministerio=ministerio)
        direccion = Direccion.objects.create(nombre="Direccion", secretaria=secretaria)
        otra_direccion = Direccion.objects.create(nombre="Otra direccion", secretaria=secretaria)
        coordinacion = Coordinacion.objects.create(nombre="Coordinacion", secretaria=secretaria, direccion=direccion)
        institucion = Institucion.objects.create(nombre="Institucion", coordinacion=coordinacion)
        otra_institucion = Institucion.objects.create(nombre="Otra institucion", direccion=otra_direccion)
        director = User.objects.create_user(username="director_test", password="Clave12345")
        coordinador = User.objects.create_user(username="coordinador_test", password="Clave12345")
        responsable = User.objects.create_user(username="responsable_test", password="Clave12345")
        externo = User.objects.create_user(username="externo_test", password="Clave12345")
        PerfilUsuario.objects.filter(usuario=director).update(direccion=direccion, cargo="director")
        PerfilUsuario.objects.filter(usuario=coordinador).update(coordinacion=coordinacion, cargo="coordinador")
        PerfilUsuario.objects.filter(usuario=responsable).update(institucion=institucion, cargo="responsable")
        PerfilUsuario.objects.filter(usuario=externo).update(institucion=otra_institucion, cargo="responsable")
        informe_coordinacion = InformeGeneralMensual.objects.create(
            usuario_creador=coordinador,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Coordinacion",
        )
        informe_institucion = InformeGeneralMensual.objects.create(
            usuario_creador=responsable,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Institucion",
        )
        informe_externo = InformeGeneralMensual.objects.create(
            usuario_creador=externo,
            mes=Mes.JULIO,
            anio=2026,
            institucion="Otra institucion",
        )
        Parte1Planificacion.objects.create(
            informe_general_mensual=informe_institucion,
            usuario_creador=responsable,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Actividad bajo direccion",
        )

        self.client.login(username="director_test", password="Clave12345")
        response = self.client.get("/?mes=5&anio=2026")

        self.assertContains(response, "Coordinacion")
        self.assertContains(response, "Institucion")
        self.assertNotContains(response, "Otra institucion")
        self.assertEqual(self.client.get(f"/informes/{informe_coordinacion.pk}/").status_code, 200)
        self.assertContains(self.client.get(f"/informes/{informe_institucion.pk}/"), "Actividad bajo direccion")
        self.assertEqual(self.client.get(f"/informes/{informe_externo.pk}/").status_code, 404)

    def test_inicio_filtra_por_mes_y_anio_con_mes_actual_por_defecto(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        usuario = User.objects.create_user(username="usuario_test", password="Clave12345")
        InformeGeneralMensual.objects.create(
            usuario_creador=usuario,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Institucion Mayo",
        )
        InformeGeneralMensual.objects.create(
            usuario_creador=usuario,
            mes=Mes.JUNIO,
            anio=2026,
            institucion="Institucion Junio",
        )

        self.client.login(username="usuario_test", password="Clave12345")
        with patch("informes.views.timezone.localdate", return_value=date(2026, 5, 8)):
            response = self.client.get("/")

        self.assertContains(response, "Institucion Mayo")
        self.assertNotContains(response, "Institucion Junio")

        response = self.client.get("/?mes=6&anio=2026")

        self.assertContains(response, "Institucion Junio")
        self.assertNotContains(response, "Institucion Mayo")

    def test_exportacion_mensual_completa_es_solo_para_superusuario_y_renumera_partes(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        admin = User.objects.create_superuser(username="admin_test", password="Clave12345")
        usuario_a = User.objects.create_user(username="usuario_a", password="Clave12345")
        usuario_b = User.objects.create_user(username="usuario_b", password="Clave12345")
        informe_a = InformeGeneralMensual.objects.create(
            usuario_creador=usuario_a,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Institucion A",
        )
        informe_b = InformeGeneralMensual.objects.create(
            usuario_creador=usuario_b,
            mes=Mes.MAYO,
            anio=2026,
            institucion="Institucion B",
        )
        Parte1Planificacion.objects.create(
            informe_general_mensual=informe_a,
            usuario_creador=usuario_a,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Parte 1 A",
        )
        Parte1Planificacion.objects.create(
            informe_general_mensual=informe_b,
            usuario_creador=usuario_b,
            mes_planificado=Mes.MAYO,
            anio_planificado=2026,
            actividad="Parte 1 B",
        )
        Parte2InformePosterior.objects.create(
            informe_general_mensual=informe_a,
            usuario_creador=usuario_a,
            sin_planificacion_asociada=True,
            mes_ejecutado=Mes.ABRIL,
            anio_ejecutado=2026,
            actividad_realizada="Parte 2 A",
        )
        Parte2InformePosterior.objects.create(
            informe_general_mensual=informe_b,
            usuario_creador=usuario_b,
            sin_planificacion_asociada=True,
            mes_ejecutado=Mes.ABRIL,
            anio_ejecutado=2026,
            actividad_realizada="Parte 2 B",
        )

        self.client.login(username="usuario_a", password="Clave12345")
        response = self.client.get("/informes/exportar-mes/?mes=5&anio=2026")
        self.assertEqual(response.status_code, 404)

        self.client.login(username="admin_test", password="Clave12345")
        response = self.client.get("/informes/exportar-mes/?mes=5&anio=2026")
        html = response.content.decode()

        self.assertEqual(response.status_code, 200)
        self.assertIn("SOLICITUD DE AUTORIZACION N&deg; 1", html)
        self.assertIn("SOLICITUD DE AUTORIZACION N&deg; 2", html)
        self.assertIn("INFORME POSTERIOR N&deg; 1", html)
        self.assertIn("INFORME POSTERIOR N&deg; 2", html)
        self.assertIn("Parte 1 A", html)
        self.assertIn("Parte 1 B", html)
        self.assertIn("Parte 2 A", html)
        self.assertIn("Parte 2 B", html)

    def test_superusuario_ve_boton_para_exportar_mes_completo(self):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        admin = User.objects.create_superuser(username="admin_test", password="Clave12345")
        self.client.login(username="admin_test", password="Clave12345")

        response = self.client.get("/?mes=5&anio=2026")

        self.assertContains(response, "Exportar mes completo")
        self.assertContains(response, "/informes/exportar-mes/?mes=5&anio=2026")

# Create your tests here.

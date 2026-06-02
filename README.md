# Proyecto de planificacion mensual

Sistema Django para gestionar un documento `InformeGeneralMensual` por mes e institucion.

## Logica principal

- Cada informe mensual contiene sus propias `Parte1Planificacion` y `Parte2InformePosterior`.
- La Parte 1 pertenece al mes planificado del informe.
- La Parte 2 pertenece al mes en que se informa y registra actividades ejecutadas el mes anterior.
- La Parte 2 puede vincular una Parte 1 del mes anterior o quedar marcada como sin planificacion asociada.
- La numeracion `N°` se reinicia por mes y por tipo de parte.

## Uso local

El proyecto lee variables desde `.env`. Si ese archivo no existe, crearlo a partir de `.env.example` y ajustar los valores si hace falta:

```powershell
Copy-Item .env.example .env
```

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Luego abrir `http://127.0.0.1:8000/`.

## Variables de entorno

- `DJANGO_SECRET_KEY`: clave secreta de Django.
- `DJANGO_DEBUG`: `True` para desarrollo, `False` para produccion.
- `DJANGO_ALLOWED_HOSTS`: hosts separados por coma.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: origenes confiables separados por coma, por ejemplo `https://midominio.com`.
- `DJANGO_LANGUAGE_CODE`: idioma de Django.
- `DJANGO_TIME_ZONE`: zona horaria.
- `DJANGO_DB_ENGINE`: `sqlite` o `postgresql`.
- `DJANGO_DB_NAME`: ruta del archivo SQLite o nombre de la base PostgreSQL.
- `DJANGO_DB_USER`: usuario de PostgreSQL.
- `DJANGO_DB_PASSWORD`: contrasena de PostgreSQL.
- `DJANGO_DB_HOST`: host de PostgreSQL.
- `DJANGO_DB_PORT`: puerto de PostgreSQL.
- `DJANGO_STATIC_URL`: URL publica de archivos estaticos.
- `DJANGO_STATIC_ROOT`: carpeta donde `collectstatic` guarda archivos estaticos.
- `DJANGO_MEDIA_URL`: URL publica de archivos subidos.
- `DJANGO_MEDIA_ROOT`: carpeta donde se guardan los archivos subidos.
- `DJANGO_EMAIL_BACKEND`: backend de email de Django.
- `DJANGO_EMAIL_HOST`: servidor SMTP.
- `DJANGO_EMAIL_PORT`: puerto SMTP.
- `DJANGO_EMAIL_HOST_USER`: usuario SMTP.
- `DJANGO_EMAIL_HOST_PASSWORD`: contrasena SMTP.
- `DJANGO_EMAIL_USE_TLS`: activa TLS para SMTP.
- `DJANGO_EMAIL_USE_SSL`: activa SSL para SMTP.
- `DJANGO_DEFAULT_FROM_EMAIL`: remitente de emails del sistema.
- `DJANGO_USER_APPROVAL_RECIPIENTS`: correos que reciben solicitudes de aprobacion, separados por coma.
- `DJANGO_USER_APPROVAL_TOKEN_MAX_AGE`: vencimiento del enlace de aprobacion en segundos.

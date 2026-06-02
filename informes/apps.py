from django.apps import AppConfig


class InformesConfig(AppConfig):
    name = 'informes'

    def ready(self):
        import informes.signals  # noqa: F401

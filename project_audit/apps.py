from django.apps import AppConfig

class AuditConfig(AppConfig):
    name = "project_audit"
    verbose_name = "Audit logs"

    def ready(self):
        from . import signals  # noqa: F401

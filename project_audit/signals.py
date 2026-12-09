from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .recording import record

@receiver(user_logged_in, dispatch_uid="project_audit.login")
def login(sender, request, user, **kwargs):
    record("sign-in", request, user)

@receiver(user_logged_out, dispatch_uid="project_audit.logout")
def logout(sender, request, user, **kwargs):
    record("sign-out", request, user)

@receiver(user_login_failed, dispatch_uid="project_audit.failed")
def failed(sender, request, **kwargs):
    record("sign-in failed", request)

import logging

from django.db import DatabaseError, transaction

from .models import AuditEvent

logger = logging.getLogger(__name__)

def record(kind, request=None, user=None, status=None):
    actor_id = str(user.pk) if getattr(user, "is_authenticated", False) else ""
    match = getattr(request, "resolver_match", None)
    # Store URL patterns only, never raw URLs, params, bodies, or credentials.
    route = (match.route or "/")[:200] if match else "(unresolved)"
    method = getattr(request, "method", "")
    if method not in {"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"}:
        method = ""
    try:
        with transaction.atomic():
            AuditEvent.objects.create(kind=kind, actor_id=actor_id[:64],
                                      route=route, method=method, status_code=status)
    except DatabaseError:
        # Logging availability must not change login or business outcomes.
        logger.warning("Could not record a project audit event.")

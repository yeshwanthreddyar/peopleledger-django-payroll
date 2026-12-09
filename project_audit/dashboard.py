from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Case, CharField, F, Q, Value, When
from django.db.models.functions import Cast, Coalesce
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .models import AuditEvent

PROJECT_NAME = "PeopleLedger"
ACCENT = "rose"

def written(text):
    return Value(text, output_field=CharField())

@never_cache
@require_safe
def dashboard(request):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path(), reverse("admin:login"))
    if not (request.user.is_active and request.user.is_staff and request.user.is_superuser):
        raise PermissionDenied

    category = request.GET.get("kind", "all")
    if category not in {"all", "request", "auth", "admin"}:
        category = "all"
    query = request.GET.get("q", "").strip()[:100]
    events = AuditEvent.objects.order_by()
    changes = LogEntry.objects.order_by()
    if category == "request":
        events = events.filter(kind="request")
    elif category == "auth":
        events = events.exclude(kind="request")
    if query:
        event_matches = Q(route__icontains=query) | Q(actor_id=query) | Q(kind__icontains=query)
        if query.isascii() and query.isdigit() and len(query) == 3:
            event_matches |= Q(status_code=int(query))
        events = events.filter(event_matches)
        changes = changes.annotate(actor_text=Cast("user_id", CharField())).filter(
            Q(content_type__model__icontains=query) | Q(actor_text=query) | Q(object_id=query)
        )

    event_rows = events.values(
        occurred=F("occurred_at"), stream=written("Application"), seq=F("pk"),
        label=F("kind"), actor=F("actor_id"), target=F("route"),
        detail=Coalesce(Cast("status_code", CharField()), written("")),
        verb=F("method"),
    )
    change_rows = changes.values(
        occurred=F("action_time"), stream=written("Django Admin"), seq=F("pk"),
        label=Case(
            When(action_flag=ADDITION, then=written("Added")),
            When(action_flag=CHANGE, then=written("Changed")),
            When(action_flag=DELETION, then=written("Deleted")),
            default=written("Admin action"),
        ),
        actor=Cast("user_id", CharField()),
        target=Coalesce(F("content_type__model"), written("Record")),
        detail=Coalesce(F("object_id"), written(""), output_field=CharField()),
        verb=written(""),
    )
    if category == "all":
        rows = event_rows.union(change_rows, all=True)
    elif category == "admin":
        rows = change_rows
    else:
        rows = event_rows
    page = Paginator(rows.order_by("-occurred", "stream", "-seq"), 50).get_page(
        request.GET.get("page", "1")[:12]
    )
    return render(request, "project_audit/dashboard.html", {
        "project": PROJECT_NAME, "accent": ACCENT, "category": category,
        "query": query, "page": page,
    })

from .recording import record

class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        match = getattr(request, "resolver_match", None)
        # Avoid recording static files, missing routes, and routine log reads.
        quiet = match and (match.namespace == "admin" or match.url_name == "project-audit-dashboard") and request.method in {"GET", "HEAD"}
        if (match and not quiet) or response.status_code >= 500:
            record("request", request, getattr(request, "user", None), response.status_code)
        return response

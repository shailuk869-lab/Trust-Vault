"""
Middleware for TrustVault.
"""

from django.http import JsonResponse


class HealthCheckMiddleware:
    """
    Respond immediately to PaaS / container health checks on /health/ before
    CommonMiddleware (ALLOWED_HOSTS) and SecurityMiddleware (SSL redirect),
    because internal orchestrator probes often use pod IPs over plain HTTP.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/health/":
            return JsonResponse({"status": "ok", "service": "trustvault"})
        return self.get_response(request)

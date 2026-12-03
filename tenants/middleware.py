from django.conf import settings
from .models import Organization, RESERVED_SLUGS


class TenantMiddleware:
    """Sets request.organization from the subdomain (None on the main site)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.organization = None
        host = request.get_host().split(":")[0].lower()

        suffix = f".{settings.BASE_DOMAIN}"
        if host.endswith(suffix):
            sub = host[: -len(suffix)]
            if sub and sub not in RESERVED_SLUGS and "." not in sub:
                request.organization = Organization.objects.filter(slug=sub).first()
        return self.get_response(request)
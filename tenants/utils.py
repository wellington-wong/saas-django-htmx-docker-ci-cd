from django.conf import settings



def org_url(request, org, path="/"):
    port = request.get_port()
    port_part = "" if port in ("80", "443") else f":{port}"
    scheme = "https" if request.is_secure() else "http"
    return f"{scheme}://{org.slug}.{settings.BASE_DOMAIN}{port_part}{path}"
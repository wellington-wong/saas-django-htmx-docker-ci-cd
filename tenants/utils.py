from django.conf import settings



def org_url(request, org, path="/"):
    _, _, port = request.get_host().partition(":")   # only present if the client used one
    port_part = f":{port}" if port else ""
    scheme = "https" if request.is_secure() else "http"
    return f"{scheme}://{org.slug}.{settings.BASE_DOMAIN}{port_part}{path}"
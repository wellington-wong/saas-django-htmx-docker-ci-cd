from django.contrib import admin
from django.urls import include, path



from django.db import connection
from django.http import HttpResponse

from billing.webhooks import stripe_webhook

def healthz(request):
    connection.ensure_connection()
    return HttpResponse("ok")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("stripe/webhook/", stripe_webhook, name="stripe_webhook"),   # main domain, no tenant

    path("settings/billing/", include("billing.urls")),               # under Settings in the nav
    path("projects/", include("app.urls")),
    path("", include("tenants.urls")),         # under Settings in the nav



    path("healthz", healthz),
]
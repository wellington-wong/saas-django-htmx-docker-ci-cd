from django.contrib import admin
from django.urls import include, path


from billing.webhooks import stripe_webhook

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("stripe/webhook/", stripe_webhook, name="stripe_webhook"),   # main domain, no tenant
    path("settings/billing/", include("billing.urls")),               # under Settings in the nav
    path("projects/", include("app.urls")),
    path("", include("tenants.urls")),
]
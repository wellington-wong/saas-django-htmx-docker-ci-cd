from django.urls import path
from . import views


urlpatterns = [
    path("", views.BillingOverview.as_view(), name="billing_overview"),
    path("checkout/<str:plan>/", views.CheckoutStart.as_view(), name="billing_checkout"),
    path("portal/", views.PortalStart.as_view(), name="billing_portal"),
]
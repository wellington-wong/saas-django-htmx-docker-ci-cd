from django.urls import path
from . import views


urlpatterns = [
    path("", views.home, name="home"),
    path("organizations/new/", views.organization_create, name="organization_create"),
        path("customers/", views.Placeholder.as_view(
            title="Customers", blurb="Customer records will live here."), name="customers"),
        path("documents/", views.Placeholder.as_view(
            title="Documents", blurb="File storage and sharing will live here."), name="documents"),
        path("calendar/", views.Placeholder.as_view(
            title="Calendar", blurb="Scheduling will live here."), name="calendar"),


        path("reports/", views.Placeholder.as_view(
            title="Reports", blurb="Reporting and exports will live here."), name="reports"),
        path("settings/", views.OrgSettings.as_view(), name="settings"),
        path("profile/", views.Profile.as_view(), name="profile"),
]
from django.urls import path
from . import views


urlpatterns = [
    path("", views.ProjectList.as_view(), name="project_list"),
    path("new/", views.ProjectCreate.as_view(), name="project_create"),
    path("<int:pk>/edit/", views.ProjectUpdate.as_view(), name="project_update"),
    path("<int:pk>/delete/", views.ProjectDelete.as_view(), name="project_delete"),
]
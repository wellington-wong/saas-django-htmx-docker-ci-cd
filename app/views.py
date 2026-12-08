from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView



from tenants.mixins import OrgAdminRequiredMixin, OrgRequiredMixin
from .forms import ProjectForm
from .models import Project

from billing.limits import limit_status
from billing.mixins import PlanLimitMixin

class ProjectScopedMixin:


    """All queries restricted to the current organization."""
    def get_queryset(self):
        return Project.objects.for_org(self.request.organization)


class ProjectList(OrgRequiredMixin, ProjectScopedMixin, ListView):
    paginate_by = 25


    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["project_limit"] = limit_status(self.request.organization, "projects")
        return ctx

class ProjectCreate(OrgRequiredMixin, PlanLimitMixin, CreateView):

    limit_resource = "projects"
    model = Project

    form_class = ProjectForm

    success_url = reverse_lazy("project_list")
    def form_valid(self, form):
        form.instance.organization = self.request.organization
        form.instance.created_by = self.request.user

        return super().form_valid(form)
class ProjectUpdate(OrgRequiredMixin, ProjectScopedMixin, UpdateView):
    form_class = ProjectForm
    success_url = reverse_lazy("project_list")


class ProjectDelete(OrgAdminRequiredMixin, ProjectScopedMixin, DeleteView):
    success_url = reverse_lazy("project_list")
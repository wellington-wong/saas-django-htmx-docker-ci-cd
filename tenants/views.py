from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django.shortcuts import render

from django.views.generic import TemplateView
from .forms import OrganizationForm
from .mixins import OrgAdminRequiredMixin, OrgRequiredMixin
from .services import create_organization
from django.conf import settings


def org_url(request, org, path="/"):
    port = request.get_port()

    port_part = "" if port in ("80", "443") else f":{port}"
    scheme = "https" if request.is_secure() else "http"
    return f"{scheme}://{org.slug}.{settings.BASE_DOMAIN}{port_part}{path}"


class OrgDashboard(OrgRequiredMixin, TemplateView):
    template_name = "tenants/dashboard.html"



def home(request):
    # On an org subdomain -> that org's dashboard
    if request.organization is not None:
        return OrgDashboard.as_view()(request)

    # Main site
    if not request.user.is_authenticated:
        return render(request, "landing.html")


    memberships = list(request.user.memberships.select_related("organization"))
    if not memberships:
        return HttpResponseRedirect("/organizations/new/")
    if len(memberships) == 1:
        return HttpResponseRedirect(org_url(request, memberships[0].organization))
    return render(request, "tenants/picker.html", {
        "memberships": [(m, org_url(request, m.organization)) for m in memberships],
    })


@login_required
def organization_create(request):
    form = OrganizationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        org = create_organization(user=request.user, name=form.cleaned_data["name"])
        return HttpResponseRedirect(org_url(request, org))
    return render(request, "tenants/create.html", {"form": form})

class Placeholder(OrgRequiredMixin, TemplateView):


   template_name = "placeholder.html"
   title = ""
   blurb = ""

   def get_context_data(self, **kwargs):
      ctx = super().get_context_data(**kwargs)
      ctx.update(title=self.title, blurb=self.blurb)
      return ctx


class OrgSettings(OrgAdminRequiredMixin, TemplateView):
  template_name = "tenants/settings.html"


class Profile(OrgRequiredMixin, TemplateView):
     template_name = "tenants/profile.html"
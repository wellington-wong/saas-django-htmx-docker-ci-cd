from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import Http404

from .models import Membership


class OrgRequiredMixin(LoginRequiredMixin):
    """Requires a valid org subdomain AND that the user belongs to it."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        if request.organization is None:
            raise Http404
        membership = Membership.objects.filter(
            user=request.user, organization=request.organization
        ).first()
        if membership is None:
            raise PermissionDenied
        request.membership = membership
        self.check_membership(membership)

        return super().dispatch(request, *args, **kwargs)
    def check_membership(self, membership):
        """Hook for subclasses to add role checks. Raise PermissionDenied to block."""


class OrgAdminRequiredMixin(OrgRequiredMixin):
    def check_membership(self, membership):
        if not membership.is_admin:
            raise PermissionDenied


class OrgOwnerRequiredMixin(OrgRequiredMixin):
    def check_membership(self, membership):
        if membership.role != Membership.Role.OWNER:
            raise PermissionDenied
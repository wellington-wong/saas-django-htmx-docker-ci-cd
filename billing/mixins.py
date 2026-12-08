from django.db import transaction
from django.shortcuts import render


from .limits import LimitExceeded, check_limit, limit_status
from .plans import PLANS


class PlanLimitMixin:
    """For CreateViews. Set `limit_resource` to a key of billing.limits.RESOURCES."""
    limit_resource = None

    def get(self, request, *args, **kwargs):


        status = limit_status(request.organization, self.limit_resource)
        if status.at_limit:
            return self.limit_reached(status)
        return super().get(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            with transaction.atomic():



                check_limit(self.request.organization, self.limit_resource, lock=True)
                return super().form_valid(form)
        except LimitExceeded as exc:
            return self.limit_reached(exc.status)

    def limit_reached(self, status):
        return render(

            self.request,
            "billing/limit_reached.html",
            {"status": status, "plan": PLANS[status.plan]},
            status=403,
        )
import stripe
from django.contrib import messages
from django.http import Http404


from django.shortcuts import redirect
from django.views import View
from django.views.generic import TemplateView

from tenants.mixins import OrgOwnerRequiredMixin
from .models import Subscription
from .plans import PAID_PLANS, PLANS, price_id_for
from .services import (

    create_checkout_session, create_portal_session, get_subscription, sync_subscription,
)

from .limits import usage_summary


class BillingOverview(OrgOwnerRequiredMixin, TemplateView):
    template_name = "billing/overview.html"



    def get(self, request, *args, **kwargs):
        session_id = request.GET.get("session_id")

        if session_id:
            self._sync_form_checkout(request, session_id)
            return redirect("billing_overview")  # clean URL
        return super().get(request, *args, **kwargs)


    def _sync_form_checkout(self, request, session_id):
        """Instant UX after paying. The webhook remains the source of truth;
        this just stops the user seeing 'Free' for a few seconds."""
        try:

            session = stripe.checkout.Session.retrieve(session_id)
            # Security: only accept a session that belongs to THIS organization.
            if session["client_reference_id"] == str(request.organization.id) and session["subscription"]:
                sync_subscription(stripe.Subscription.retrieve(session["subscription"]))



                messages.success(request, "Thanks! Your subscription is active.")
        except stripe.StripeError:
            messages.info(request, "Payment received. Your plan will update in a moment.")

    def get_context_data(self, **kwargs):



        ctx = super().get_context_data(**kwargs)
        sub = get_subscription(self.request.organization)
        ctx.update(
            subscription=sub,
            current_plan=PLANS[sub.effective_plan],
            plans=[(key, PLANS[key]) for key in PAID_PLANS if price_id_for(key)],
            usage=usage_summary(self.request.organization),
        )
        return ctx


class CheckoutStart(OrgOwnerRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, plan):
        if plan not in PAID_PLANS or not price_id_for(plan):
            raise Http404
        sub = get_subscription(request.organization)
        try:


            if sub.stripe_subscription_id and sub.status in Subscription.ACTIVE_STATUSES:
                # Already subscribed: change plans in the portal, never create a second subscription.
                return redirect(create_portal_session(request, sub)["url"])
            return redirect(create_checkout_session(request, request.organization, plan)["url"])
        except stripe.StripeError:
            messages.error(request, "We couldn't reach Stripe. Please try again.")
            return redirect("billing_overview")



class PortalStart(OrgOwnerRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request):
        sub = get_subscription(request.organization)
        if not sub.stripe_customer_id:
            messages.info(request, "Choose a plan first.")
            return redirect("billing_overview")

        try:

            return redirect(create_portal_session(request, sub)["url"])
        except stripe.StripeError:
            messages.error(request, "We couldn't open the billing portal. Please try again.")
            return redirect("billing_overview")
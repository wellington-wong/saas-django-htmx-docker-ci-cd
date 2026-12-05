import logging

import stripe

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import StripeEvent
from .services import sync_subscription


logger = logging.getLogger(__name__)
SUBSCRIPTION_EVENTS = {
    "customer.subscription.created",
    "customer.subscription.updated",
    "customer.subscription.deleted",
}


def handle_event(event):

    etype, obj = event["type"], event["data"]["object"]

    if etype == "checkout.session.completed":
        if obj["mode"] == "subscription" and obj["subscription"]:
            sync_subscription(stripe.Subscription.retrieve(obj["subscription"]))
    elif etype in SUBSCRIPTION_EVENTS:
        # Re-fetch instead of trusting the payload: immune to out-of-order delivery.
        sync_subscription(stripe.Subscription.retrieve(obj["id"]))
    elif etype == "invoice.payment_failed":

        # Status flips to past_due via a subscription.updated event. Dunning emails go here later.
        logger.warning("Payment failed for customer %s", obj.get("customer"))


@csrf_exempt
@require_POST
def stripe_webhook(request):
    try:
        event = stripe.Webhook.construct_event(


            request.body,
            request.META.get("HTTP_STRIPE_SIGNATURE", ""),
            settings.STRIPE_WEBHOOK_SECRET,
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse(status=400)

    # One transaction: if handling raises, the "seen" marker rolls back and Stripe's retry reprocesses.


    with transaction.atomic():
        _, created = StripeEvent.objects.get_or_create(
            id=event["id"], defaults={"type": event["type"]}
        )
        if created:
            handle_event(event)
    return HttpResponse(status=200)
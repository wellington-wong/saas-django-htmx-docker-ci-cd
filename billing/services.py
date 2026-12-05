import logging
from datetime import datetime, timezone


import stripe
from django.conf import settings
from django.db import transaction
from django.urls import reverse

from .models import Subscription
from .plans import plan_for_price_id, price_id_for

logger = logging.getLogger(__name__)

stripe.api_key = settings.STRIPE_SECRET_KEY
def _get(obj, key, default=None):
    """Safe field access that works on Stripe objects and plain dicts.
    Use obj["items"], never obj.items: on dict-like objects `.items` is a method."""
    try:
        value = obj[key]
    except (KeyError, AttributeError, TypeError):
        return default
    return default if value is None else value


def get_subscription(org) -> Subscription:
    return Subscription.objects.get_or_create(organization=org)[0]


@transaction.atomic
def ensure_customer(org, email: str) -> Subscription:
    """Create the Stripe customer once per org. The row lock plus the idempotency key
    stop two simultaneous clicks from creating two customers."""

    sub = Subscription.objects.select_for_update().get_or_create(organization=org)[0]
    if not sub.stripe_customer_id:
        customer = stripe.Customer.create(
            name=org.name,
            email=email,
            metadata={"org_id": str(org.id)},
            idempotency_key=f"org-customer-{org.id}",
        )
        sub.stripe_customer_id = customer["id"]



        sub.save(update_fields=["stripe_customer_id", "updated_at"])
    return sub


def create_checkout_session(request, org, plan: str):
    sub = ensure_customer(org, request.user.email)
    billing_url = request.build_absolute_uri(reverse("billing_overview"))


    return stripe.checkout.Session.create(
        mode="subscription",
        customer=sub.stripe_customer_id,
        client_reference_id=str(org.id),
        line_items=[{"price": price_id_for(plan), "quantity": 1}],
        subscription_data={"metadata": {"org_id": str(org.id), "plan": plan}},
        allow_promotion_codes=True,
        success_url=billing_url + "?session_id={CHECKOUT_SESSION_ID}",

        cancel_url=billing_url,
    )


def create_portal_session(request, sub: Subscription):
    return stripe.billing_portal.Session.create(
        customer=sub.stripe_customer_id,
        return_url=request.build_absolute_uri(reverse("billing_overview")),
    )


def _period_end(stripe_sub):
    items = _get(_get(stripe_sub, "items", {}), "data", [])
    stamps = [s for s in (_get(i, "current_period_end") for i in items) if s]
    ts = max(stamps) if stamps else _get(stripe_sub, "current_period_end")  # legacy API fallback
    return datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None


def sync_subscription(stripe_sub):



    """Copy Stripe's subscription state onto our row. Safe to call repeatedly."""
    customer_id = _get(stripe_sub, "customer")
    sub = Subscription.objects.filter(stripe_customer_id=customer_id).first()
    if sub is None:  # fallback: metadata we attached at checkout
        org_id = _get(_get(stripe_sub, "metadata", {}), "org_id")
        sub = Subscription.objects.filter(organization_id=org_id).first() if org_id else None
    if sub is None:

        logger.error("No local subscription for Stripe customer %s", customer_id)
        return None

    status = stripe_sub["status"]
    items = _get(_get(stripe_sub, "items", {}), "data", [])
    price_id = _get(_get(items[0], "price", {}), "id") if items else None
    plan = plan_for_price_id(price_id)

    if plan is None and status not in ("canceled", "incomplete_expired"):


        logger.error("Unknown Stripe price %s on subscription %s", price_id, stripe_sub["id"])
        plan = sub.plan  # keep what we had rather than guessing

    sub.stripe_customer_id = customer_id
    sub.status = status
    sub.current_period_end = _period_end(stripe_sub)
    sub.cancel_at_period_end = bool(
        _get(stripe_sub, "cancel_at_period_end") or _get(stripe_sub, "cancel_at")

    )
    if status in ("canceled", "incomplete_expired"):
        sub.plan, sub.stripe_subscription_id = "free", ""
        sub.cancel_at_period_end = False
    else:
        sub.plan, sub.stripe_subscription_id = plan, stripe_sub["id"]
    sub.save()
    return sub
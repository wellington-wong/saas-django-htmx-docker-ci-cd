import stripe
from django.conf import settings
from django.shortcuts import redirect

stripe.api_key = settings.STRIPE_SECRET_KEY

def checkout(request, price_id):
    org = request.organization
    sub, _ = Subscription.objects.get_or_create(organization=org)
    if not sub.stripe_customer_id:
        customer = stripe.Customer.create(name=org.name, metadata={"org_id": org.id})
        sub.stripe_customer_id = customer.id
        sub.save()

    session = stripe.checkout.Session.create(
        customer=sub.stripe_customer_id,
        mode="subscription",
        line_items=[{"price": price_id, "quantity": 1}],
        success_url=request.build_absolute_uri("/billing/success/"),
        cancel_url=request.build_absolute_uri("/billing/"),
    )
    return redirect(session.url)
import stripe
from django.http import HttpResponse



from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
@csrf_exempt
def stripe_webhook(request):
    try:
        event = stripe.Webhook.construct_event(
            request.body,
            request.META["HTTP_STRIPE_SIGNATURE"],

            settings.STRIPE_WEBHOOK_SECRET,
        )
    except Exception:
        return HttpResponse(status=400)

    if event["type"] in (
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",

    ):
        data = event["data"]["object"]
        sub = Subscription.objects.get(stripe_customer_id=data["customer"])
        sub.stripe_subscription_id = data["id"]
        sub.status = data["status"]
        sub.save()
        # also map price ID -> plan name here
    return HttpResponse(status=200)
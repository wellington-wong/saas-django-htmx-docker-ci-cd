from django.db import models
from django.db.models import Q



from tenants.models import Organization
class Subscription(models.Model):
    # Stripe statuses that keep paid features switched on.
    # past_due = payment failed but Stripe is still retrying (a grace period).
    ACTIVE_STATUSES = {"active", "trialing", "past_due"}

    organization = models.OneToOneField(
        Organization, on_delete=models.CASCADE, related_name="subscription"

    )
    stripe_customer_id = models.CharField(max_length=255, blank=True)
    stripe_subscription_id = models.CharField(max_length=255, blank=True)
    plan = models.CharField(max_length=20, default="free")
    status = models.CharField(max_length=30, default="none")
    current_period_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)


    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["stripe_customer_id"],
                condition=~Q(stripe_customer_id=""),
                name="unique_stripe_customer",
            )
        ]


    def __str__(self):
        return f"{self.organization} · {self.effective_plan} ({self.status})"

    @property
    def effective_plan(self) -> str:
        """The plan the org may actually use right now. Always gate features on this."""
        return self.plan if self.status in self.ACTIVE_STATUSES else "free"

    @property


    def is_paid(self) -> bool:
        return self.effective_plan != "free"


class StripeEvent(models.Model):
    """Processed webhook events, for idempotency (Stripe retries and can duplicate)."""
    id = models.CharField(primary_key=True, max_length=255)
    type = models.CharField(max_length=100)


    received_at = models.DateTimeField(auto_now_add=True)
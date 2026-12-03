from django.db import models
from tenants.models import Organization


class Subscription(models.Model):
    organization = models.OneToOneField(Organization, on_delete=models.CASCADE)
    stripe_customer_id = models.CharField(max_length=100, blank=True)
    stripe_subscription_id = models.CharField(max_length=100, blank=True)
    plan = models.CharField(max_length=20, default="free")  # free / pro / team
    status = models.CharField(max_length=20, default="active")
    current_period_end = models.DateTimeField(null=True, blank=True)
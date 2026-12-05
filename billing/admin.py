from django.contrib import admin
from .models import Subscription, StripeEvent


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("organization", "plan", "status", "current_period_end")
    list_filter = ("plan", "status")
    search_fields = ("organization__name", "stripe_customer_id")
    readonly_fields = ("stripe_customer_id", "stripe_subscription_id")


@admin.register(StripeEvent)

class StripeEventAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "received_at")
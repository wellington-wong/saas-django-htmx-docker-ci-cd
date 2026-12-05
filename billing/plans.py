from django.conf import settings

PLANS = {

    "free": {"name": "Free", "price": "$0", "limits": {"projects": 3}},
    "pro":  {"name": "Pro",  "price": "$29 / month", "limits": {"projects": 50}},
    "team": {"name": "Team", "price": "$99 / month", "limits": {"projects": 1000}},
}
PAID_PLANS = ("pro", "team")


def price_id_for(plan: str) -> str:
    return settings.STRIPE_PRICES.get(plan, "")


def plan_for_price_id(price_id: str):
    for plan, pid in settings.STRIPE_PRICES.items():
        if pid and pid == price_id:
            return plan
    return None
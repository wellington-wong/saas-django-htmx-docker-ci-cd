from dataclasses import dataclass
from typing import Optional


from .models import Subscription
from .plans import PLANS


def _count_projects(org):
    from app.models import Project  # imported lazily to avoid an import cycle
    return Project.objects.for_org(org).count()





RESOURCES = {
    "projects": {"label": "Projects", "count": _count_projects},
}


@dataclass(frozen=True)
class LimitStatus:

    resource: str
    label: str
    plan: str
    used: int
    limit: Optional[int]  # None = unlimited

    @property
    def at_limit(self) -> bool:
        return self.limit is not None and self.used >= self.limit

    @property
    def over_limit(self) -> bool:
        """Possible after a downgrade: more existing items than the plan allows."""
        return self.limit is not None and self.used > self.limit

    @property
    def percent(self) -> int:
        if not self.limit:
            return 0
        return min(100, round(self.used * 100 / self.limit))


class LimitExceeded(Exception):
    def __init__(self, status: LimitStatus):
        self.status = status
        super().__init__(f"{status.label} limit reached ({status.used}/{status.limit}) on {status.plan}")


def plan_for(org) -> str:
    # Query fresh instead of using org.subscription, which can be stale within a request.
    sub = Subscription.objects.filter(organization=org).first()
    return sub.effective_plan if sub else "free"


def limit_status(org, resource: str) -> LimitStatus:
    plan = plan_for(org)
    cfg = RESOURCES[resource]
    return LimitStatus(
        resource=resource,
        label=cfg["label"],
        plan=plan,
        used=cfg["count"](org),
        limit=PLANS[plan]["limits"].get(resource),
    )


def can_create(org, resource: str) -> bool:
    return not limit_status(org, resource).at_limit


def usage_summary(org) -> list:
    return [limit_status(org, r) for r in RESOURCES]


def check_limit(org, resource: str, *, lock: bool = False) -> LimitStatus:
    """Raise LimitExceeded if the org can't create another `resource`.

    With lock=True (call inside transaction.atomic()), the org's subscription row is
    locked first, so concurrent creates for the same org are serialized and the count
    is read after any competing create has committed (PostgreSQL's default READ COMMITTED).
    """
    if lock:
        Subscription.objects.select_for_update().get_or_create(organization=org)
    status = limit_status(org, resource)
    if status.at_limit:
        raise LimitExceeded(status)
    return status
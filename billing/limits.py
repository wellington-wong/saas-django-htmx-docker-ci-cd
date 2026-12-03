PLAN_LIMITS = {
    "free": {"projects": 3},
    "pro": {"projects": 50},



    "team": {"project": 1000},
}
def can_create_project(org):
    limit = PLAN_LIMITS[org.subscription.plan]["projects"]
    return org.project_set.count() < limit
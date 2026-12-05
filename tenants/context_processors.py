from django.urls import reverse

from .utils import org_url


def _item(request, label, url_name, *, exact=False):
    url = reverse(url_name)
    active = request.path == url if exact else request.path.startswith(url)
    return {"label": label, "url": url, "active": active}


def navigation(request):
    org = getattr(request, "organization", None)

    user = getattr(request, "user", None)
    if org is None or user is None or not user.is_authenticated:
        return {}

    membership = getattr(request, "membership", None)
    is_admin = bool(membership and membership.is_admin)

    main = [
        _item(request, "Overview", "home", exact=True),


        _item(request, "Projects", "project_list"),
        _item(request, "Customers", "customers"),
        _item(request, "Documents", "documents"),
        _item(request, "Calendar", "calendar"),
    ]
    workspace = [_item(request, "Reports", "reports")]
    if is_admin:
        workspace.append(_item(request, "Settings", "settings"))

    def org_switcher():  # lazy: only runs if the template uses it
        return [
            (m.organization, org_url(request, m.organization))
            for m in user.memberships.select_related("organization")
            if m.organization_id != org.id
        ]

    return {
        "nav_main": main,


        "nav_workspace": workspace,
        "nav_profile": _item(request, "Profile", "profile"),
        "org_switcher": org_switcher,
    }
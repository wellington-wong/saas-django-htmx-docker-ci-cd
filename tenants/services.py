from django.db import transaction
from django.utils.text import slugify


from .models import Organization, Membership, RESERVED_SLUGS
def generate_unique_slug(name: str) -> str:
    base = slugify(name)[:50] or "org"
    if base in RESERVED_SLUGS:
        base = f"{base}-team"
    slug, n = base, 2
    while Organization.objects.filter(slug=slug).exists() or slug in RESERVED_SLUGS:
        slug = f"{base}-{n}"
        n += 1

    return slug

@transaction.atomic
def create_organization(*, user, name: str) -> Organization:
    org = Organization.objects.create(name=name, slug=generate_unique_slug(name))
    Membership.objects.create(user=user, organization=org, role=Membership.Role.OWNER)
    return org
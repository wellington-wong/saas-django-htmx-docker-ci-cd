from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from .services import create_organization

User = get_user_model()
from tenants.models import Membership



@override_settings(BASE_DOMAIN="example.test", ALLOWED_HOSTS=[".example.test"],
                   SESSION_COOKIE_DOMAIN=None, CSRF_COOKIE_DOMAIN=None)
class TenantIsolationTests(TestCase):
    def setUp(self):

        self.alice = User.objects.create_user("alice@x.com", "pw12345!")
        self.bob = User.objects.create_user("bob@x.com", "pw12345!")


        self.org_a = create_organization(user=self.alice, name="Acme")
        self.org_b = create_organization(user=self.bob, name="Beta")

    def test_member_can_access_own_org(self):
        self.client.force_login(self.alice)

        r = self.client.get("/", HTTP_HOST="acme.example.test")
        self.assertEqual(r.status_code, 200)


    def test_non_member_is_forbidden(self):
        self.client.force_login(self.alice)
        r = self.client.get("/", HTTP_HOST="beta.example.test")
        self.assertEqual(r.status_code, 403)


    def test_anonymous_is_redirected_to_login(self):
        r = self.client.get("/", HTTP_HOST="acme.example.test")
        self.assertEqual(r.status_code, 302)


    def test_creator_is_owner(self):
        self.assertEqual(self.org_a.memberships.get(user=self.alice).role, "owner")

    def test_slug_collision_and_reserved(self):


        carol = User.objects.create_user("carol@x.com", "pw123451")
        dup = create_organization(user=carol, name="Acme")
        reserved = create_organization(user=carol, name="admin")
        self.assertEqual(dup.slug, "acme-2")
        self.assertNotEqual(reserved.slug, "admin")
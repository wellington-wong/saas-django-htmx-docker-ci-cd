from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings


from tenants.models import Membership
from tenants.services import create_organization
from .models import Project

User = get_user_model()
ACME = "acme.example.test"
BETA = "beta.example.test"



@override_settings(BASE_DOMAIN="example.test", ALLOWED_HOSTS=[".example.test"],
                   SESSION_COOKIE_DOMAIN=None, CSRF_COOKIE_DOMAIN=None)
class ProjectTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice@x.com", "pw12345!")
        self.bob = User.objects.create_user("bob@x.com", "pw12345!")
        self.org_a = create_organization(user=self.alice, name="Acme")
        self.org_b = create_organization(user=self.bob, name="Beta")
        self.proj_a = Project.objects.create(organization=self.org_a, name="A-proj")


        self.proj_b = Project.objects.create(organization=self.org_b, name="B-proj")
    def test_list_only_shows_own_org_projects(self):
        self.client.force_login(self.alice)
        r = self.client.get("/projects/", HTTP_HOST=ACME)
        self.assertContains(r, "A-proj")
        self.assertNotContains(r, "B-proj")

    def test_cannot_edit_other_orgs_project_via_own_subdomain(self):

        self.client.force_login(self.alice)
        r = self.client.post(f"/projects/{self.proj_b.pk}/edit/",
                             {"name": "hacked"}, HTTP_HOST=ACME)
        self.assertEqual(r.status_code, 404)
        self.proj_b.refresh_from_db()
        self.assertEqual(self.proj_b.name, "B-proj")

    def test_cannot_access_other_orgs_subdomain(self):
        self.client.force_login(self.alice)
        r = self.client.get("/projects/", HTTP_HOST=BETA)


        r = self.client.get("/projects/", HTTP_HOST=BETA)
        self.assertEqual(r.status_code, 403)

    def test_create_sets_org_and_creator_server_side(self):
        self.client.force_login(self.alice)
        r = self.client.post("/projects/new/", {
            "name": "New", "organization": self.org_b.pk,  # forged field

        }, HTTP_HOST=ACME)
        self.assertEqual(r.status_code, 302)
        p = Project.objects.get(name="New")
        self.assertEqual(p.organization, self.org_a)
        self.assertEqual(p.created_by, self.alice)

    def test_member_cannot_delete_but_admin_can(self):
        carol = User.objects.create_user("carol@x.com", "pw12345!")
        m = Membership.objects.create(user=carol, organization=self.org_a,
                                      role=Membership.Role.MEMBER)
        self.client.force_login(carol)
        r = self.client.post(f"/projects/{self.proj_a.pk}/delete/", HTTP_HOST=ACME)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Project.objects.filter(pk=self.proj_a.pk).exists())

        m.role = Membership.Role.ADMIN
        m.save()
        r = self.client.post(f"/projects/{self.proj_a.pk}/delete/", HTTP_HOST=ACME)
        self.assertEqual(r.status_code, 302)


        self.assertFalse(Project.objects.filter(pk=self.proj_a.pk).exists())
    def test_projects_not_available_on_main_site(self):
        self.client.force_login(self.alice)
        r = self.client.get("/projects/", HTTP_HOST="example.test")
        self.assertEqual(r.status_code, 404)
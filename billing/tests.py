from unittest.mock import patch

import stripe

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from tenants.models import Membership
from tenants.services import create_organization
from .models import StripeEvent
from .services import get_subscription, sync_subscription

from django.db import transaction

from app.models import Project
from .limits import LimitExceeded, check_limit, limit_status
from .plans import PLANS

User = get_user_model()


HOST, MAIN = "acme.example.test", "example.test"
SETTINGS = dict(

    BASE_DOMAIN="example.test", ALLOWED_HOSTS=[".example.test"],
    SESSION_COOKIE_DOMAIN=None, CSRF_COOKIE_DOMAIN=None,
    STRIPE_PRICES={"pro": "price_pro", "team": "price_team"},
    STRIPE_WEBHOOK_SECRET="whsec_test",
)


FREE_LIMIT = PLANS["free"]["limits"]["projects"]




def fake_sub(customer="cus_1", status="active", price="price_pro", cancel=False):
    return {

        "id": "sub_1", "customer": customer, "status": status,
        "cancel_at_period_end": cancel, "cancel_at": None, "metadata": {},
        "items": {"data": [{"price": {"id": price}, "current_period_end": 1893456000}]},
    }


@override_settings(**SETTINGS)




class BillingTestBase(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@x.com", "pw12345!")

        self.member = User.objects.create_user("member@x.com", "pw12345!")
        self.org = create_organization(user=self.owner, name="Acme")
        Membership.objects.create(user=self.member, organization=self.org,
                                  role=Membership.Role.MEMBER)
        self.sub = get_subscription(self.org)


        self.sub.stripe_customer_id = "cus_1"
        self.sub.save()


class SyncTests(BillingTestBase):
    def test_active_sync_sets_plan_and_period_from_items(self):
        sync_subscription(fake_sub())
        self.sub.refresh_from_db()

        self.assertEqual(self.sub.effective_plan, "pro")
        self.assertEqual(self.sub.current_period_end.year, 2030)




    def test_canceled_resets_to_free(self):
        sync_subscription(fake_sub())
        sync_subscription(fake_sub(status="canceled"))
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.effective_plan, "free")
        self.assertEqual(self.sub.stripe_subscription_id, "")


    def test_unpaid_status_means_free_access(self):
        sync_subscription(fake_sub(status="unpaid"))
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.effective_plan, "free")

    def test_past_due_keeps_access_during_retries(self):
        sync_subscription(fake_sub(status="past_due"))
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.effective_plan, "pro")

    def test_unknown_price_does_not_change_plan(self):
        sync_subscription(fake_sub(price="price_mystery"))
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.plan, "free")


class WebhookTests(BillingTestBase):
    def post(self):
        return self.client.post("/stripe/webhook/", data="{}", content_type="application/json",



                                HTTP_HOST=MAIN, HTTP_STRIPE_SIGNATURE="t=1,v1=x")
    @patch("stripe.Webhook.construct_event",
           side_effect=stripe.SignatureVerificationError("bad", "sig"))
    def test_bad_signature_rejected(self, _):
        self.assertEqual(self.post().status_code, 400)

    @patch("stripe.Subscription.retrieve", return_value=fake_sub())

    @patch("stripe.Webhook.construct_event")
    def test_subscription_event_syncs_and_is_idempotent(self, construct, retrieve):
        construct.return_value = {
            "id": "evt_1", "type": "customer.subscription.updated",
            "data": {"object": {"id": "sub_1"}},
        }
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post().status_code, 200)  # Stripe retry / duplicate
        self.sub.refresh_from_db()

        self.assertEqual(self.sub.effective_plan, "pro")
        self.assertEqual(retrieve.call_count, 1)
        self.assertEqual(StripeEvent.objects.count(), 1)


class CheckoutTests(BillingTestBase):
    @patch("stripe.checkout.Session.create")
    def test_member_cannot_start_checkout(self, create):
        self.client.force_login(self.member)

        r = self.client.post("/settings/billing/checkout/pro/", HTTP_HOST=HOST)
        self.assertEqual(r.status_code, 403)
        create.assert_not_called()

    def test_unknown_plan_is_404(self):
        self.client.force_login(self.owner)
        r = self.client.post("/settings/billing/checkout/enterprise/", HTTP_HOST=HOST)
        self.assertEqual(r.status_code, 404)



    @patch("stripe.checkout.Session.create", return_value={"url": "https://checkout.stripe.test/x"})
    @patch("stripe.Customer.create", return_value={"id": "cus_new"})
    def test_owner_checkout_creates_customer_once(self, customer_create, session_create):
        self.sub.stripe_customer_id = ""
        self.sub.save()
        self.client.force_login(self.owner)
        for _ in range(2):
            r = self.client.post("/settings/billing/checkout/pro/", HTTP_HOST=HOST)


            self.assertEqual(r.status_code, 302)

            self.assertEqual(r["Location"], "https://checkout.stripe.test/x")
        self.assertEqual(customer_create.call_count, 1)
        kwargs = session_create.call_args.kwargs
        self.assertEqual(kwargs["line_items"][0]["price"], "price_pro")
        self.assertEqual(kwargs["client_reference_id"], str(self.org.id))


    @patch("stripe.billing_portal.Session.create", return_value={"url": "https://portal.stripe.test/p"})
    @patch("stripe.checkout.Session.create")




    def test_already_subscribed_goes_to_portal_not_checkout(self, checkout, portal):

        sync_subscription(fake_sub())

        self.client.force_login(self.owner)
        r = self.client.post("/settings/billing/checkout/team/", HTTP_HOST=HOST)
        self.assertEqual(r["Location"], "https://portal.stripe.test/p")

        checkout.assert_not_called()

class SuccessRedirectTests(BillingTestBase):

    @patch("stripe.Subscription.retrieve", return_value=fake_sub())


    @patch("stripe.checkout.Session.retrieve")
    def test_own_session_syncs(self, session, _):
        session.return_value = {"client_reference_id": str(self.org.id), "subscription": "sub_1"}
        self.client.force_login(self.owner)



        self.client.get("/settings/billing/?session_id=cs_1", HTTP_HOST=HOST)

        self.sub.refresh_from_db()
        self.assertEqual(self.sub.effective_plan, "pro")


    @patch("stripe.Subscription.retrieve", return_value=fake_sub())
    @patch("stripe.checkout.Session.retrieve")


    def test_other_orgs_session_is_ignored(self, session, retrieve):


        session.return_value = {"client_reference_id": "99999", "subscription": "sub_1"}
        self.client.force_login(self.owner)
        self.client.get("/settings/billing/?session_id=cs_evil", HTTP_HOST=HOST)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.effective_plan, "free")
        retrieve.assert_not_called()





class LimitTests(BillingTestBase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.owner)

    def make_projects(self, n, org=None):
        org = org or self.org


        return [Project.objects.create(organization=org, name=f"p{i}") for i in range(n)]

    def create(self, name="new"):
        return self.client.post("/projects/new/", {"name": name}, HTTP_HOST=HOST)

    def count(self):
        return Project.objects.filter(organization=self.org).count()



    def test_free_org_can_create_under_limit(self):
        self.make_projects(FREE_LIMIT - 1)
        self.assertEqual(self.create().status_code, 302)
        self.assertEqual(self.count(), FREE_LIMIT)

    def test_free_org_blocked_at_limit_on_post_and_get(self):
        self.make_projects(FREE_LIMIT)
        self.assertEqual(self.create().status_code, 403)



        self.assertEqual(self.count(), FREE_LIMIT)
        r = self.client.get("/projects/new/", HTTP_HOST=HOST)
        self.assertContains(r, "limit", status_code=403)

    def test_member_is_told_to_ask_an_owner(self):
        self.make_projects(FREE_LIMIT)
        self.client.force_login(self.member)

        r = self.client.get("/projects/new/", HTTP_HOST=HOST)
        self.assertContains(r, "Ask an owner", status_code=403)

    def test_paid_plan_raises_the_limit(self):
        self.make_projects(FREE_LIMIT)
        sync_subscription(fake_sub())
        self.assertEqual(self.create().status_code, 302)

    def test_past_due_keeps_paid_limits_during_retries(self):


        self.make_projects(FREE_LIMIT)
        sync_subscription(fake_sub(status="past_due"))
        self.assertEqual(self.create().status_code, 302)

    def test_cancellation_keeps_data_but_blocks_new_creates(self):
        projects = self.make_projects(FREE_LIMIT + 2)
        sync_subscription(fake_sub())                    # was on Pro
        sync_subscription(fake_sub(status="canceled"))   # now back to Free

        self.assertEqual(self.count(), FREE_LIMIT + 2)   # nothing deleted
        self.assertEqual(self.create().status_code, 403)  # can't add more
        self.assertContains(self.client.get("/projects/", HTTP_HOST=HOST), "p0")  # still visible
        r = self.client.post(f"/projects/{projects[0].pk}/edit/", {"name": "renamed"}, HTTP_HOST=HOST)
        self.assertEqual(r.status_code, 302)              # still editable
        projects[0].refresh_from_db()
        self.assertEqual(projects[0].name, "renamed")

    def test_deleting_back_under_limit_allows_creating_again(self):

        projects = self.make_projects(FREE_LIMIT + 2)
        sync_subscription(fake_sub(status="canceled"))
        for p in projects[:3]:
            self.assertEqual(
                self.client.post(f"/projects/{p.pk}/delete/", HTTP_HOST=HOST).status_code, 302)
        self.assertEqual(self.count(), FREE_LIMIT - 1)
        self.assertEqual(self.create().status_code, 302)

    def test_other_orgs_projects_do_not_count(self):


        bob = User.objects.create_user("bob@x.com", "pw12345!")
        other = create_organization(user=bob, name="Beta")
        self.make_projects(FREE_LIMIT + 5, org=other)
        self.assertEqual(self.create().status_code, 302)

    def test_locked_check_raises_at_limit(self):
        self.make_projects(FREE_LIMIT)

        with transaction.atomic():
            with self.assertRaises(LimitExceeded):
                check_limit(self.org, "projects", lock=True)

    def test_limit_status_numbers(self):
        self.make_projects(FREE_LIMIT)
        s = limit_status(self.org, "projects")
        self.assertEqual((s.used, s.limit, s.at_limit, s.over_limit, s.percent),
                         (FREE_LIMIT, FREE_LIMIT, True, False, 100))



        self.make_projects(2)
        self.assertTrue(limit_status(self.org, "projects").over_limit)

    def test_billing_page_shows_usage(self):
        self.make_projects(2)
        r = self.client.get("/settings/billing/", HTTP_HOST=HOST)
        self.assertContains(r, f"2 / {FREE_LIMIT}")
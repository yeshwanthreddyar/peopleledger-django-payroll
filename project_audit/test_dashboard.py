from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import AuditEvent

@override_settings(ALLOWED_HOSTS=["localhost", "testserver", "127.0.0.1"])
class DashboardTests(TestCase):
    def setUp(self):
        model = get_user_model()
        self.owner = model.objects.create_superuser("dash-owner", password="temporary-dashboard-test")
        self.staff = model.objects.create_user("dash-staff", is_staff=True)
        self.url = reverse("project-audit-dashboard")

    def test_only_signed_in_superusers_can_open_dashboard(self):
        response = self.client.get(self.url)
        self.assertRedirects(response, "/admin/login/?next=/admin/logs/")
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertNotContains(self.client.get(self.url), "Activity timeline", status_code=403)
        self.client.logout()
        response = self.client.post("/admin/login/", {"username": self.owner.username,
                                    "password": "temporary-dashboard-test", "next": self.url})
        self.assertRedirects(response, self.url)
        self.assertIn("no-store", self.client.get(self.url)["Cache-Control"])
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_timeline_combines_records_and_filters(self):
        self.client.force_login(self.owner)
        AuditEvent.objects.create(kind="request", route="test-example/", status_code=404)
        AuditEvent.objects.create(kind="sign-in failed", route="login/")
        LogEntry.objects.create(user=self.owner, object_id="78903", action_flag=CHANGE,
                                object_repr="private-custom-label", change_message="private-note")
        response = self.client.get(self.url)
        for seen in ("test-example/", "Sign-in failed", "78903"):
            self.assertContains(response, seen)
        for hidden in ("private-custom-label", "private-note"):
            self.assertNotContains(response, hidden)
        response = self.client.get(self.url, {"kind": "admin", "q": "78903"})
        self.assertContains(response, "78903")
        self.assertNotContains(response, "test-example/")
        self.assertContains(self.client.get(self.url, {"q": "404"}), "test-example/")
        self.assertFalse(AuditEvent.objects.filter(route="admin/logs/", method="GET").exists())

    def test_all_event_pages_are_reachable_with_filters(self):
        self.client.force_login(self.owner)
        AuditEvent.objects.bulk_create([
            AuditEvent(kind="request", route=f"route-{i}/") for i in range(57)
        ])
        response = self.client.get(self.url, {"kind": "request", "q": "route-"})
        self.assertContains(response, "Page 1 of 2")
        self.assertContains(response, "kind=request&amp;q=route-&amp;page=2")
        response = self.client.get(self.url, {"kind": "request", "q": "route-", "page": 2})
        self.assertContains(response, "Page 2 of 2")
        self.assertContains(response, "route-0/")

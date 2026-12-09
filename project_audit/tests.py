from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import AuditEvent

@override_settings(ALLOWED_HOSTS=["localhost", "testserver", "127.0.0.1"])
class AuditTests(TestCase):
    def test_admin_logs_are_private_and_read_only(self):
        users = get_user_model()
        owner = users.objects.create_superuser("audit-owner", password="temporary-test-only")
        staff = users.objects.create_user("audit-staff", is_staff=True)
        regular = users.objects.create_user("audit-regular")
        urls = [reverse("admin:project_audit_auditevent_changelist"),
                reverse("admin:admin_logentry_changelist")]
        client = Client()
        for url in urls:
            self.assertEqual(client.get(url).status_code, 302)
        client.force_login(regular)
        for url in urls:
            self.assertEqual(client.get(url).status_code, 302)
        client.force_login(staff)
        for url in urls:
            self.assertEqual(client.get(url).status_code, 403)
        client.force_login(owner)
        for url in urls:
            self.assertEqual(client.get(url).status_code, 200)
        self.assertEqual(client.post(reverse("admin:project_audit_auditevent_add")).status_code, 403)

    def test_admin_login_success_and_fail_do_not_store_secrets(self):
        owner = get_user_model().objects.create_superuser(
            "audit-owner", password="temporary-test-only")
        client = Client()
        url = reverse("admin:login") + "?private_query=do-not-record"
        client.post(url, {"username": "private-attempt", "password": "wrong-secret"})
        response = client.post(url, {"username": owner.username, "password": "temporary-test-only"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(AuditEvent.objects.filter(kind="sign-in", actor_id=str(owner.pk)).exists())
        self.assertTrue(AuditEvent.objects.filter(kind="sign-in failed", actor_id="").exists())
        self.assertTrue(AuditEvent.objects.filter(kind="request", route="admin/login/", method="POST").exists())
        data = str(list(AuditEvent.objects.values()))
        for value in ("private-attempt", "wrong-secret", "temporary-test-only", "private_query"):
            self.assertNotIn(value, data)

from datetime import timedelta
from decimal import Decimal
from io import StringIO
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import Attendance, Employee, LeaveRequest, Payslip


class PortalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        with override_settings(DEBUG=True):
            call_command("seed_demo", stdout=StringIO())
        users = get_user_model().objects
        cls.hr = users.get(username="demo_hr")
        cls.maya = users.get(username="demo_maya")
        cls.owen = users.get(username="demo_owen")

    def test_seen_entry_points_and_dashboard(self):
        self.assertRedirects(self.client.get("/"), "/login/?next=/")
        self.assertContains(self.client.get("/login/"), "PeopleLedger")
        self.assertContains(self.client.get("/register/"), "Self-registration")
        self.client.force_login(self.hr)
        for path, title in [("/", "Active employees"), ("/employees/", "Maya Iyer"), ("/attendance/", "Attendance history"), ("/leave/", "Approval history"), ("/payroll/", "Generate payslips")]:
            self.assertContains(self.client.get(path), title)

    def test_builtin_login_is_csrf_protected(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(reverse("login"))
        token = page.cookies["csrftoken"].value
        data = {"username": "demo_maya", "password": "PeopleDemo!42"}
        self.assertEqual(client.post(reverse("login"), data).status_code, 403)
        self.assertRedirects(client.post(reverse("login"), {**data, "csrfmiddlewaretoken": token}), "/")

    def test_self_registration_does_not_grant_hr_or_existing_employee_data(self):
        result = self.client.post("/register/", {"username":"new_employee","first_name":"Avery","last_name":"Stone","password1":"Willow%Ocean123","password2":"Willow%Ocean123"})
        self.assertRedirects(result, "/login/")
        user = get_user_model().objects.get(username="new_employee")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_perm("people.manage_people"))
        self.assertFalse(user.has_perm("people.run_payroll"))
        self.client.force_login(user)
        self.assertContains(self.client.get("/"), "Awaiting HR profile")
        self.assertEqual(self.client.get("/employees/").status_code, 403)
        self.assertEqual(self.client.post(reverse("clock",args=["in"])).status_code, 403)
        self.assertNotContains(self.client.get("/payroll/"), "Maya Iyer")
        self.client.force_login(self.hr)
        self.assertRedirects(self.client.post("/employees/", {"username":"new_employee", "employee_code":"PL-201", "department":"Support", "job_title":"Specialist", "base_salary":"45000.00"}), "/employees/")
        self.assertEqual(Employee.objects.get(user=user).name, "Avery Stone")

    def test_employee_attendance_is_unique_and_closes(self):
        self.client.force_login(self.maya)
        endpoint = reverse("clock",args=["in"])
        self.assertEqual(self.client.get(endpoint).status_code, 405)
        self.assertRedirects(self.client.post(endpoint), "/attendance/")
        self.client.post(endpoint)
        rows = Attendance.objects.filter(employee=self.maya.employee, date=timezone.localdate())
        self.assertEqual(rows.count(), 1)
        self.assertIsNone(rows.get().clock_out)
        self.assertRedirects(self.client.post(reverse("clock", args=["out"])), "/attendance/")
        self.assertIsNotNone(rows.get().clock_out)
        self.assertNotContains(self.client.get("/attendance/"), "Owen Li")

    def test_leave_can_be_approved_once_only_by_hr(self):
        self.client.force_login(self.maya)
        dt = (timezone.localdate()+timedelta(days=22)).isoformat()
        data = {"start":dt,"end":dt,"kind":"paid","reason":"Demo appointment"}
        self.assertRedirects(self.client.post("/leave/", data), "/leave/")
        duplicate = self.client.post("/leave/", data)
        self.assertContains(duplicate, "already overlaps")
        row = LeaveRequest.objects.get(employee=self.maya.employee, start=dt)
        endpoint = reverse("decide-leave",args=[row.pk])
        self.assertEqual(self.client.post(endpoint,{"decision":"approved"}).status_code, 403)
        self.client.force_login(self.hr)
        self.assertRedirects(self.client.post(endpoint,{"decision":"approved"}), "/leave/")
        self.client.post(endpoint,{"decision":"declined"})
        row.refresh_from_db()
        self.assertEqual(row.status,"approved")
        self.assertEqual(row.reviewed_by,self.hr)

    def test_payroll_prorates_and_does_not_overwrite_snapshots(self):
        old = Payslip.objects.get(employee=self.maya.employee)
        self.assertEqual(old.paid_leave_days, 1)
        self.assertEqual(old.gross, (old.base_salary * Decimal(old.worked_days + old.paid_leave_days) / old.scheduled_days).quantize(Decimal(".01")))
        self.assertEqual(old.net, old.gross)
        url = reverse("generate-payroll")
        self.client.force_login(self.maya)
        self.assertEqual(self.client.post(url, {"month":old.period.strftime("%Y-%m")}).status_code, 403)
        self.client.force_login(self.hr)
        n = Payslip.objects.count()
        self.assertRedirects(self.client.post(url, {"month":old.period.strftime("%Y-%m")}), "/payroll/")
        self.assertEqual(Payslip.objects.count(), n)
        self.assertRedirects(self.client.post(url, {"month":timezone.localdate().strftime("%Y-%m")}), "/payroll/")
        self.assertEqual(Payslip.objects.count(), n)

    def test_pdf_is_downloadable_but_not_visible_to_other_employees(self):
        own = Payslip.objects.get(employee=self.maya.employee)
        other = Payslip.objects.get(employee=self.owen.employee)
        self.client.force_login(self.maya)
        response = self.client.get(reverse("payslip-pdf",args=[own.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF-"))
        self.assertEqual(self.client.get(reverse("payslip-pdf",args=[other.pk])).status_code, 404)
        self.assertNotContains(self.client.get("/payroll/"), "Owen Li")


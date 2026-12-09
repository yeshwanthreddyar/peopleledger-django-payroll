from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


class Employee(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="employee")
    employee_code = models.SlugField(max_length=24, unique=True)
    department = models.CharField(max_length=80)
    job_title = models.CharField(max_length=100)
    base_salary = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["employee_code"]
        permissions = [("manage_people", "Manage employees and attendance"), ("approve_leave", "Approve or decline leave"), ("run_payroll", "Run payroll and see all payslips")]
        constraints = [models.CheckConstraint(condition=Q(base_salary__gte=0), name="employee_salary_nonnegative")]

    @property
    def name(self):
        return self.user.get_full_name() or self.user.get_username()

    def __str__(self):
        return f"{self.name} ({self.employee_code})"


class Attendance(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="attendance")
    date = models.DateField()
    clock_in = models.DateTimeField()
    clock_out = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date", "employee_id"]
        constraints = [
            models.UniqueConstraint(fields=("employee", "date"), name="attendance_once_per_day"),
            models.CheckConstraint(condition=Q(clock_out__isnull=True) | Q(clock_out__gte=F("clock_in")), name="attendance_clock_order"),
        ]


class LeaveRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        DECLINED = "declined", "Declined"

    class Kind(models.TextChoices):
        PAID = "paid", "Paid leave"
        UNPAID = "unpaid", "Unpaid leave"

    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="leave_requests")
    start = models.DateField()
    end = models.DateField()
    kind = models.CharField(max_length=8, choices=Kind.choices)
    reason = models.CharField(max_length=400)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="reviewed_leaves")

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [models.CheckConstraint(condition=Q(end__gte=F("start")), name="leave_date_order")]


class Payslip(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="payslips")
    period = models.DateField(help_text="First day of the payroll month")
    base_salary = models.DecimalField(max_digits=12, decimal_places=2)
    scheduled_days = models.PositiveSmallIntegerField()
    worked_days = models.PositiveSmallIntegerField()
    paid_leave_days = models.PositiveSmallIntegerField()
    gross = models.DecimalField(max_digits=12, decimal_places=2)
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="generated_payslips")

    class Meta:
        ordering = ["-period", "employee_id"]
        constraints = [models.UniqueConstraint(fields=("employee", "period"), name="one_payslip_per_employee_period")]

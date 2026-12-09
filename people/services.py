from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from .models import Attendance, Employee, LeaveRequest, Payslip


def weekdays(start, end):
    return {start + timedelta(days=n) for n in range((end - start).days + 1) if (start + timedelta(days=n)).weekday() < 5}


@transaction.atomic
def run_payroll(month, actor):
    last = date(month.year, month.month, monthrange(month.year, month.month)[1])
    scheduled = weekdays(month, last)
    generated = 0
    for employee in Employee.objects.select_for_update().filter(active=True):
        if Payslip.objects.filter(employee=employee, period=month).exists():
            continue
        worked = set(Attendance.objects.filter(employee=employee, date__range=(month, last), clock_out__isnull=False).values_list("date", flat=True)) & scheduled
        leaves = LeaveRequest.objects.filter(employee=employee, status=LeaveRequest.Status.APPROVED, kind=LeaveRequest.Kind.PAID, start__lte=last, end__gte=month)
        paid = set()
        for leave in leaves:
            paid.update(weekdays(max(month, leave.start), min(last, leave.end)))
        paid -= worked
        gross = (employee.base_salary * (len(worked) + len(paid)) / len(scheduled)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        Payslip.objects.create(employee=employee, period=month, base_salary=employee.base_salary, scheduled_days=len(scheduled), worked_days=len(worked), paid_leave_days=len(paid), gross=gross, deductions=0, net=gross, created_by=actor)
        generated += 1
    return generated

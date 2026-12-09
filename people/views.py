from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from io import BytesIO
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from .forms import EmployeeForm, LeaveForm, PayrollForm, RegistrationForm
from .models import Attendance, Employee, LeaveRequest, Payslip
from .services import run_payroll


def signed_in(view):
    return never_cache(login_required(view))


def hr(permission):
    def decorator(view):
        return signed_in(permission_required(f"people.{permission}", raise_exception=True)(view))
    return decorator


def employee_for(request, required=False):
    employee = getattr(request.user, "employee", None)
    if required and (not employee or not employee.active):
        raise PermissionDenied("An active employee profile is required.")
    return employee


def scoped(request, qs, permission):
    if request.user.has_perm(f"people.{permission}"):
        return qs
    employee = employee_for(request)
    return qs.filter(employee=employee) if employee else qs.none()


@signed_in
def dashboard(request):
    today = timezone.localdate()
    employee = employee_for(request)
    manager = request.user.has_perm("people.manage_people")
    activity = scoped(request, Attendance.objects.select_related("employee__user"), "manage_people")
    leave = scoped(request, LeaveRequest.objects.select_related("employee__user"), "approve_leave")
    slips = scoped(request, Payslip.objects.select_related("employee__user"), "run_payroll")
    recent_month = slips.values_list("period", flat=True).first()
    today_row = Attendance.objects.filter(employee=employee, date=today).first() if employee else None
    return render(request, "people/dashboard.html", {
        "manager": manager, "employee": employee, "today": today, "today_row": today_row,
        "headcount": Employee.objects.filter(active=True).count() if manager else None,
        "today_count": activity.filter(date=today).count(),
        "pending_count": leave.filter(status=LeaveRequest.Status.PENDING).count(),
        "last_net": slips.filter(period=recent_month).aggregate(total=Sum("net"))["total"] if recent_month else None,
        "recent_leave": leave[:5], "recent_slips": slips[:5],
    })


@signed_in
def attendance(request):
    employee = employee_for(request)
    today = timezone.localdate()
    rows = scoped(request, Attendance.objects.select_related("employee__user"), "manage_people")
    today_row = Attendance.objects.filter(employee=employee, date=today).first() if employee else None
    return render(request, "people/attendance.html", {"rows": rows[:90], "today_row": today_row, "employee": employee, "today": today})


@signed_in
@require_POST
def clock(request, action):
    employee = employee_for(request, required=True)
    now = timezone.now()
    today = timezone.localdate(now)
    if action == "in":
        _, created = Attendance.objects.get_or_create(employee=employee, date=today, defaults={"clock_in": now})
        if created:
            messages.success(request, "Clocked in for today.")
        else:
            messages.info(request, "Today's attendance has already been recorded.")
    elif action == "out":
        updated = Attendance.objects.filter(employee=employee, date=today, clock_out__isnull=True, clock_in__lte=now).update(clock_out=now)
        if updated:
            messages.success(request, "Clocked out. Today's shift is complete.")
        else:
            messages.error(request, "No open shift to clock out from.")
    else:
        messages.error(request, "Unknown attendance action.")
    return redirect("attendance")


@signed_in
def leaves(request):
    employee = employee_for(request)
    form = LeaveForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        employee_for(request, required=True)
        if form.is_valid():
            with transaction.atomic():
                Employee.objects.select_for_update().get(pk=employee.pk)
                overlaps = employee.leave_requests.exclude(status=LeaveRequest.Status.DECLINED).filter(start__lte=form.cleaned_data["end"], end__gte=form.cleaned_data["start"])
                if overlaps.exists():
                    form.add_error(None, "A pending or approved request already overlaps these dates.")
                else:
                    leave = form.save(commit=False)
                    leave.employee = employee
                    leave.save()
                    messages.success(request, "Leave request sent to HR.")
                    return redirect("leaves")
    rows = scoped(request, LeaveRequest.objects.select_related("employee__user"), "approve_leave")
    return render(request, "people/leaves.html", {"form": form, "rows": rows[:75], "employee": employee})


@hr("approve_leave")
@require_POST
def decide_leave(request, pk):
    decision = request.POST.get("decision")
    if decision not in (LeaveRequest.Status.APPROVED, LeaveRequest.Status.DECLINED):
        messages.error(request, "Select a valid decision.")
    else:
        row = get_object_or_404(LeaveRequest, pk=pk)
        updated = LeaveRequest.objects.filter(pk=row.pk, status=LeaveRequest.Status.PENDING).update(status=decision, reviewed_by=request.user, reviewed_at=timezone.now())
        if updated:
            messages.success(request, f"Leave request {decision}.")
        else:
            messages.info(request, "This request has already been reviewed.")
    return redirect("leaves")


@signed_in
def payroll(request):
    rows = scoped(request, Payslip.objects.select_related("employee__user"), "run_payroll")
    prior_month = (timezone.localdate().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    form = PayrollForm(initial={"month": prior_month})
    return render(request, "people/payroll.html", {"form": form, "rows": rows[:90]})


@hr("run_payroll")
@require_POST
def generate_payroll(request):
    form = PayrollForm(request.POST)
    if not form.is_valid():
        for error in form.errors.get("month", []):
            messages.error(request, error)
    else:
        n = run_payroll(form.cleaned_data["month"], request.user)
        messages.success(request, f"Created {n} new payslip{'s' if n != 1 else ''}. Existing payslips were not changed.")
    return redirect("payroll")


@signed_in
def payslip_pdf(request, pk):
    qs = scoped(request, Payslip.objects.select_related("employee__user"), "run_payroll")
    slip = get_object_or_404(qs, pk=pk)
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    w, h = A4
    pdf.setTitle(f"PeopleLedger Payslip {slip.period:%Y-%m}")
    pdf.setFillColor(HexColor("#1C3935"))
    pdf.rect(0, h - 200, w, 200, stroke=0, fill=1)
    pdf.setFillColor(HexColor("#ffc29a"))
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(52, h - 55, "PEOPLELEDGER  /  PAYROLL RECORD")
    pdf.setFillColor(HexColor("#ffffff"))
    pdf.setFont("Helvetica-Bold", 31)
    pdf.drawString(52, h - 103, "Monthly payslip")
    pdf.setFont("Helvetica", 14)
    pdf.drawString(52, h - 139, slip.period.strftime("%B %Y"))
    pdf.setFillColor(HexColor("#1C3935"))
    pdf.setFont("Helvetica-Bold", 17)
    name = " ".join(slip.employee.name.split())[:56]
    pdf.drawString(52, h - 245, name)
    pdf.setFont("Helvetica", 11)
    pdf.drawString(52, h - 268, f"Employee ID: {slip.employee.employee_code}")
    labels = [
        ("Monthly base salary", f"INR {slip.base_salary:,.2f}"),
        ("Scheduled weekdays", str(slip.scheduled_days)),
        ("Completed attendance days", str(slip.worked_days)),
        ("Approved paid-leave days", str(slip.paid_leave_days)),
        ("Gross pay", f"INR {slip.gross:,.2f}"),
        ("Demo deductions", f"INR {slip.deductions:,.2f}"),
        ("Net pay", f"INR {slip.net:,.2f}"),
    ]
    y = h - 315
    for label, amount in labels:
        pdf.setStrokeColor(HexColor("#e9e1df"))
        pdf.line(52, y - 14, w - 52, y - 14)
        pdf.setFont("Helvetica-Bold" if label == "Net pay" else "Helvetica", 13)
        pdf.drawString(52, y, label)
        pdf.drawRightString(w - 52, y, amount)
        y -= 36
    pdf.setFont("Helvetica", 9)
    pdf.drawString(52, 67, "Demo calculation only. This is not a statutory payslip or payment confirmation.")
    pdf.showPage()
    pdf.save()
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename=f"payslip-{slip.employee.employee_code}-{slip.period:%Y-%m}.pdf", content_type="application/pdf")


@hr("manage_people")
def employees(request):
    form = EmployeeForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                vals = form.cleaned_data
                user = getattr(form, "existing_user", None) or get_user_model().objects.create_user(username=vals["username"], first_name=vals["first_name"], last_name=vals["last_name"], password=vals["password"])
                employee = form.save(commit=False)
                employee.user = user
                employee.save()
        except IntegrityError:
            form.add_error(None, "Employee identifier or username is already in use.")
        else:
            messages.success(request, f"Added {employee.name} to the team.")
            return redirect("employees")
    rows = Employee.objects.select_related("user")
    return render(request, "people/employees.html", {"form": form, "rows": rows[:100]})

@never_cache
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Account created. Sign in and ask HR to link your employee profile.")
        return redirect("login")
    return render(request, "registration/register.html", {"form": form})

from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("", views.dashboard, name="dashboard"),
    path("employees/", views.employees, name="employees"),
    path("attendance/", views.attendance, name="attendance"),
    path("attendance/clock/<slug:action>/", views.clock, name="clock"),
    path("leave/", views.leaves, name="leaves"),
    path("leave/<int:pk>/decision/", views.decide_leave, name="decide-leave"),
    path("payroll/", views.payroll, name="payroll"),
    path("payroll/generate/", views.generate_payroll, name="generate-payroll"),
    path("payroll/<int:pk>/pdf/", views.payslip_pdf, name="payslip-pdf"),
]

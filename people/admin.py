from django.contrib import admin
from .models import Attendance, Employee, LeaveRequest, Payslip

admin.site.register(Employee)
admin.site.register(Attendance)
admin.site.register(LeaveRequest)


@admin.register(Payslip)
class PayslipAdmin(admin.ModelAdmin):
    list_display = ("employee", "period", "net", "created_at")
    readonly_fields = tuple(field.name for field in Payslip._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

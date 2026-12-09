from datetime import date
from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models import Employee, LeaveRequest


class LeaveForm(forms.ModelForm):
    class Meta:
        model = LeaveRequest
        fields = ["start", "end", "kind", "reason"]
        widgets = {
            "start": forms.DateInput(attrs={"type": "date"}),
            "end": forms.DateInput(attrs={"type": "date"}),
            "reason": forms.Textarea(attrs={"rows": 3, "placeholder": "Give HR a short note"}),
        }

    def clean(self):
        values = super().clean()
        start, end = values.get("start"), values.get("end")
        if start and end and end < start:
            self.add_error("end", "End date cannot be before the start date.")
        if start and start < timezone.localdate():
            self.add_error("start", "Choose today or a future date.")
        if start and end and (end - start).days > 366:
            self.add_error("end", "Requests can cover at most one year.")
        return values


class PayrollForm(forms.Form):
    month = forms.CharField(label="Payroll month", widget=forms.TextInput(attrs={"type": "month"}))

    def clean_month(self):
        raw = self.cleaned_data["month"]
        try:
            if len(raw) != 7:
                raise ValueError()
            month = date.fromisoformat(raw + "-01")
        except ValueError:
            raise ValidationError("Choose a month in YYYY-MM format.")
        if month >= timezone.localdate().replace(day=1):
            raise ValidationError("Choose a completed calendar month.")
        return month


class EmployeeForm(forms.ModelForm):
    username = forms.CharField(max_length=150, validators=[get_user_model()._meta.get_field("username").validators[0]])
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    password = forms.CharField(widget=forms.PasswordInput, min_length=8, required=False, help_text="Leave blank to link an existing, unassigned account.")

    class Meta:
        model = Employee
        fields = ["username", "first_name", "last_name", "employee_code", "department", "job_title", "base_salary", "password"]

    def clean(self):
        values = super().clean()
        username = values.get("username")
        if not username:
            return values
        U = get_user_model()
        user = U.objects.filter(username__iexact=username).first()
        if user:
            is_hr = any(user.has_perm(f"people.{p}") for p in ("manage_people", "approve_leave", "run_payroll"))
            if user.is_staff or user.is_superuser or is_hr or not user.is_active or hasattr(user, "employee"):
                self.add_error("username", "That account cannot be linked to an employee profile.")
            elif values.get("password") or values.get("first_name") or values.get("last_name"):
                self.add_error("password", "An existing account keeps its name and password. Leave all three fields blank to link it.")
            else:
                self.existing_user = user
        else:
            for field in ("first_name", "last_name", "password"):
                if not values.get(field) and field not in self.errors:
                    self.add_error(field, "Required when creating a new account.")
            if values.get("password"):
                new_user = U(username=username, first_name=values.get("first_name"), last_name=values.get("last_name"))
                try:
                    password_validation.validate_password(values["password"], new_user)
                except ValidationError as exc:
                    self.add_error("password", exc)
        return values


class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "first_name", "last_name")

    def clean_username(self):
        username = super().clean_username()
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise ValidationError("That username is already taken.")
        return username

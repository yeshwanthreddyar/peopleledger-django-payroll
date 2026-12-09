from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.conf import settings
from django.utils import timezone
from people.models import Attendance, Employee, LeaveRequest
from people.services import run_payroll, weekdays


class Command(BaseCommand):
    help = "Create fictional local-demo users, attendance, leave, and one completed payroll month."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data can only be seeded when DJANGO_DEBUG=1.")
        U = get_user_model()
        group, _ = Group.objects.get_or_create(name="HR managers")
        group.permissions.add(*Permission.objects.filter(content_type__app_label="people", codename__in=["manage_people","approve_leave","run_payroll"]))

        def demo_user(username, first, last, password):
            user = U.objects.filter(username=username).first()
            if not user:
                return U.objects.create_user(username=username, first_name=first, last_name=last, email=f"{username}@example.test", password=password)
            if user.email != f"{username}@example.test":
                raise CommandError(f"Demo username {username} conflicts with an existing account. Seed on an empty local database.")
            return user

        manager = demo_user("demo_hr", "Morgan", "Brooks", "PeopleDemo!42")
        manager.groups.add(group)
        workers = [
            ("demo_maya","Maya","Iyer","PL-101","Design","Product Designer","92000.00"),
            ("demo_owen","Owen","Li","PL-102","Engineering","Platform Engineer","114000.00"),
            ("demo_sana","Sana","Rao","PL-103","Operations","People Coordinator","67000.00"),
        ]
        today = timezone.localdate()
        month = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        last = date(month.year,month.month,monthrange(month.year,month.month)[1])
        dates = sorted(weekdays(month, last))
        for idx,(username,first,last_name,code,department,title,salary) in enumerate(workers):
            user = demo_user(username,first,last_name,"PeopleDemo!42")
            e, _ = Employee.objects.get_or_create(user=user, defaults={"employee_code":code,"department":department,"job_title":title,"base_salary":Decimal(salary)})
            for day in dates[:len(dates) - idx - 2]:
                Attendance.objects.get_or_create(employee=e,date=day,defaults={
                    "clock_in":timezone.make_aware(datetime.combine(day,time(9,30))),
                    "clock_out":timezone.make_aware(datetime.combine(day,time(17,45))),
                })
            if idx == 0:
                LeaveRequest.objects.get_or_create(employee=e,start=dates[-2],end=dates[-2], defaults={"kind":"paid","reason":"Family appointment (demo)","status":"approved","reviewed_by":manager,"reviewed_at":timezone.now()})
            start = today + timedelta(days=idx+5)
            LeaveRequest.objects.get_or_create(employee=e,start=start,end=start,defaults={"kind":"paid" if idx!=2 else "unpaid","reason":["Planned day off (demo)","Travel day (demo)","Personal day (demo)"][idx]})
        run_payroll(month,manager)
        self.stdout.write(self.style.SUCCESS("Demo ready: demo_hr or demo_maya / PeopleDemo!42 (local only)."))

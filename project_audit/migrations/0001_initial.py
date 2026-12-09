from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="AuditEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                          serialize=False, verbose_name="ID")),
                ("occurred_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("kind", models.CharField(db_index=True, max_length=20)),
                ("actor_id", models.CharField(blank=True, db_index=True, max_length=64)),
                ("route", models.CharField(blank=True, max_length=200)),
                ("method", models.CharField(blank=True, max_length=8)),
                ("status_code", models.PositiveSmallIntegerField(blank=True, null=True)),
            ],
            options={"ordering": ("-occurred_at", "-pk"),
                     "verbose_name": "Request or sign-in event",
                     "verbose_name_plural": "Request and sign-in events"},
        ),
    ]

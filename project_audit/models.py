from django.db import models

class AuditEvent(models.Model):
    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)
    kind = models.CharField(max_length=20, db_index=True)
    actor_id = models.CharField(max_length=64, blank=True, db_index=True)
    route = models.CharField(max_length=200, blank=True)
    method = models.CharField(max_length=8, blank=True)
    status_code = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ("-occurred_at", "-pk")
        verbose_name = "Request or sign-in event"
        verbose_name_plural = "Request and sign-in events"

    def __str__(self):
        return f"{self.kind} #{self.pk}"

from django.conf import settings
from django.db import models

class GuestUsage(models.Model):
    key = models.CharField(max_length=64)
    date = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["key", "date"], name="one_row_per_guest_day")]


class GoogleAccount(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    sub = models.CharField(max_length=255, unique=True)  # Google's permanent user ID

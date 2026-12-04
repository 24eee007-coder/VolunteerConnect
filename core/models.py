
from django.db import models
from django.contrib.auth.models import User
import uuid


class Shift(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    location = models.CharField(max_length=200)
    zone = models.CharField(
    max_length=100,
    blank=True,
    null=True
)
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    capacity = models.PositiveIntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)

    organizer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="organized_shifts"
    )

    def __str__(self):
        return self.title

    @property
    def registered_count(self):
        return self.registrations.count()

    @property
    def spots_remaining(self):
        return max(0, self.capacity - self.registered_count)


class Registration(models.Model):
    volunteer = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="registrations"
    )

    shift = models.ForeignKey(
        Shift,
        on_delete=models.CASCADE,
        related_name="registrations"
    )

    registered_at = models.DateTimeField(auto_now_add=True)

    attendance_marked = models.BooleanField(default=False)

    attendance_marked_at = models.DateTimeField(
        null=True,
        blank=True
    )

    attendance_marked_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="marked_attendances"
    )

    reminder_sent = models.BooleanField(default=False)

    certificate_code = models.UUIDField(
        default=uuid.uuid4,
        editable=False
    )

    class Meta:
        unique_together = ('volunteer', 'shift')

    def __str__(self):
        return f"{self.volunteer.username} - {self.shift.title}"

    @property
    def shift_hours(self):
        start = self.shift.start_time
        end = self.shift.end_time

        minutes = (
            (end.hour * 60 + end.minute) -
            (start.hour * 60 + start.minute)
        )

        return max(0, minutes / 60)

    @property
    def verified_hours(self):
        if self.attendance_marked:
            return self.shift_hours
        return 0


class Notification(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications"
    )

    message = models.CharField(max_length=255)

    created_at = models.DateTimeField(auto_now_add=True)

    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} - {self.message}"


class Feedback(models.Model):
    registration = models.OneToOneField(
        Registration,
        on_delete=models.CASCADE,
        related_name="feedback"
    )

    rating = models.PositiveSmallIntegerField()

    comment = models.TextField(blank=True)

    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-submitted_at']

    def __str__(self):
        return f"Feedback - {self.registration.volunteer.username}"

    def save(self, *args, **kwargs):
        if not 1 <= self.rating <= 5:
            raise ValueError("Rating must be between 1 and 5.")

        super().save(*args, **kwargs)
class AuditLog(models.Model):
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    action = models.CharField(max_length=100)
    model_name = models.CharField(max_length=100)
    object_id = models.CharField(max_length=100)
    details = models.TextField(blank=True)
    old_value = models.TextField(blank=True, null=True)
    new_value = models.TextField(blank=True, null=True)
    result = models.CharField(max_length=50, default='SUCCESS')
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.action} - {self.model_name}"
    # =========================
# USER ROLE PROFILE
# =========================

class UserProfile(models.Model):

    ROLE_CHOICES = [
        ('ADMIN', 'Admin'),
        ('ORGANIZER', 'Organizer'),
        ('ZONE_LEAD', 'Zone Lead'),
        ('VOLUNTEER', 'Volunteer'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='VOLUNTEER'
    )

    zone = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    def __str__(self):
        return f"{self.user.username} - {self.role}"
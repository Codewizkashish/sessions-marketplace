from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Count, Q
from django.utils import timezone


class SessionQuerySet(models.QuerySet):
    def with_seats(self):
        """Annotate seats_taken: confirmed bookings plus unexpired payment holds."""
        holding = Q(bookings__status="confirmed") | Q(
            bookings__status="pending", bookings__hold_expires_at__gt=timezone.now()
        )
        return self.annotate(seats_taken=Count("bookings", filter=holding))

    def bookable(self):
        return self.filter(status=Session.Status.PUBLISHED, starts_at__gt=timezone.now())


class Session(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CANCELLED = "cancelled", "Cancelled"

    class Category(models.TextChoices):
        MEDITATION = "meditation", "Meditation"
        YOGA = "yoga", "Yoga"
        BREATHWORK = "breathwork", "Breathwork"
        SOUND = "sound", "Sound healing"
        WISDOM = "wisdom", "Wisdom talks"

    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions"
    )
    title = models.CharField(max_length=140)
    description = models.TextField(max_length=5000)
    category = models.CharField(max_length=20, choices=Category.choices)
    image = models.ImageField(upload_to="sessions/", blank=True)
    price = models.DecimalField(
        "price (INR)",
        max_digits=8,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    starts_at = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(
        validators=[MinValueValidator(10), MaxValueValidator(1440)]
    )
    ends_at = models.DateTimeField(editable=False)
    capacity = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(1000)]
    )
    location = models.CharField(max_length=200, default="Online")
    # Only shown to the creator and to people with a confirmed booking.
    meeting_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PUBLISHED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = SessionQuerySet.as_manager()

    class Meta:
        ordering = ["starts_at", "id"]
        indexes = [models.Index(fields=["status", "starts_at"])]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        self.ends_at = self.starts_at + timedelta(minutes=self.duration_minutes)
        super().save(*args, **kwargs)

    @property
    def has_started(self):
        return self.starts_at <= timezone.now()

    @property
    def image_url(self):
        return self.image.url if self.image else ""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from catalog.models import Session


class BookingQuerySet(models.QuerySet):
    def active(self):
        """Bookings that currently hold a seat."""
        return self.filter(
            Q(status=Booking.Status.CONFIRMED)
            | Q(status=Booking.Status.PENDING, hold_expires_at__gt=timezone.now())
        )

    def without_abandoned(self):
        """Hide checkouts that were started but never paid."""
        return self.exclude(status=Booking.Status.PENDING, hold_expires_at__lte=timezone.now())


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting payment"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    class Payment(models.TextChoices):
        NOT_REQUIRED = "not_required", "Not required"
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        REFUND_PENDING = "refund_pending", "Refund in progress"
        REFUNDED = "refunded", "Refunded"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings"
    )
    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(max_length=10, choices=Status.choices)
    payment_status = models.CharField(max_length=15, choices=Payment.choices)
    # Price at booking time, so later price changes don't affect it.
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    razorpay_order_id = models.CharField(max_length=64, blank=True, db_index=True)
    razorpay_payment_id = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    objects = BookingQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "session"],
                condition=Q(status__in=["pending", "confirmed"]),
                name="one_open_booking_per_user_and_session",
            )
        ]

    def __str__(self):
        return f"Booking {self.pk} ({self.status})"

    @property
    def amount_paise(self):
        return int(self.amount * 100)

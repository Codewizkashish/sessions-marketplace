"""Booking rules. Every seat change happens while holding the session's row lock.

Lock order is always session first, then booking. Calls to Razorpay are made
outside database transactions so a slow gateway never blocks other bookings.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from catalog.models import Session
from core.exceptions import Conflict, PaymentGatewayError

from . import razorpay
from .models import Booking

logger = logging.getLogger(__name__)


def _seat_available(session, ignoring=None):
    others = session.bookings.active()
    if ignoring:
        others = others.exclude(pk=ignoring.pk)
    return others.count() < session.capacity


@transaction.atomic
def _reserve(user, session_id):
    session = Session.objects.select_for_update().filter(pk=session_id).first()
    if session is None or session.status == Session.Status.DRAFT:
        raise NotFound("This session does not exist.")
    if session.creator_id == user.id:
        raise ValidationError({"detail": "You can't book your own session."})
    if session.status == Session.Status.CANCELLED:
        raise Conflict("This session has been cancelled.")
    if session.has_started:
        raise Conflict("This session has already started.")

    booking = session.bookings.filter(user=user).exclude(status=Booking.Status.CANCELLED).first()
    if booking and booking.status == Booking.Status.CONFIRMED:
        raise Conflict("You have already booked this session.")
    if not _seat_available(session, ignoring=booking):
        raise Conflict("This session is fully booked.")
    if booking and booking.amount != session.price:
        # The price changed since checkout was opened: start again.
        _mark_cancelled(booking)
        booking = None

    if session.price == 0:
        return Booking.objects.create(
            user=user,
            session=session,
            status=Booking.Status.CONFIRMED,
            payment_status=Booking.Payment.NOT_REQUIRED,
            amount=0,
        )
    if not razorpay.is_configured():
        raise Conflict("Online payments are not set up yet, so paid sessions can't be booked.")
    booking = booking or Booking(
        user=user,
        session=session,
        status=Booking.Status.PENDING,
        payment_status=Booking.Payment.PENDING,
        amount=session.price,
    )
    booking.hold_expires_at = timezone.now() + timedelta(minutes=settings.PAYMENT_HOLD_MINUTES)
    booking.save()
    return booking


def book(user, session_id):
    """Confirm a free booking, or hold a seat and open a Razorpay order."""
    booking = _reserve(user, session_id)
    if booking.status == Booking.Status.PENDING and not booking.razorpay_order_id:
        try:
            order_id = razorpay.create_order(booking.amount_paise, f"booking-{booking.pk}")
        except PaymentGatewayError:
            # Release the seat straight away; nothing can have been paid yet.
            Booking.objects.filter(
                pk=booking.pk, status=Booking.Status.PENDING, razorpay_order_id=""
            ).update(status=Booking.Status.CANCELLED, cancelled_at=timezone.now())
            raise
        # A double click may have created two orders: keep the first.
        Booking.objects.filter(pk=booking.pk, razorpay_order_id="").update(
            razorpay_order_id=order_id
        )
        booking.refresh_from_db()
    return booking


def _lock_booking(booking_id):
    session_id = Booking.objects.values_list("session_id", flat=True).get(pk=booking_id)
    session = Session.objects.select_for_update().get(pk=session_id)
    booking = Booking.objects.select_for_update().get(pk=booking_id)
    return session, booking


def _mark_cancelled(booking):
    booking.status = Booking.Status.CANCELLED
    booking.cancelled_at = timezone.now()
    if booking.payment_status == Booking.Payment.PAID:
        booking.payment_status = Booking.Payment.REFUND_PENDING
    booking.save()


def process_refund(booking):
    """Send a pending refund. On failure it stays pending for retry_refunds."""
    if booking.payment_status != Booking.Payment.REFUND_PENDING:
        return
    try:
        razorpay.refund(booking.razorpay_payment_id)
    except PaymentGatewayError:
        logger.exception("Refund for booking %s failed and will be retried", booking.pk)
        return
    booking.payment_status = Booking.Payment.REFUNDED
    booking.save(update_fields=["payment_status"])


def record_payment(booking, payment_id):
    """Confirm a booking once its money has arrived.

    Reached from both the browser and the webhook, in either order. A payment
    that arrives after the seat was lost is refunded.
    """
    payment = razorpay.fetch_payment(payment_id)
    if payment.get("order_id") != booking.razorpay_order_id or (
        payment.get("amount") != booking.amount_paise or payment.get("currency") != "INR"
    ):
        raise ValidationError({"detail": "This payment does not belong to the booking."})
    if payment.get("status") == "authorized":
        payment = razorpay.capture(payment_id, booking.amount_paise)
    if payment.get("status") != "captured":
        raise ValidationError({"detail": "The payment was not completed."})

    with transaction.atomic():
        session, booking = _lock_booking(booking.pk)
        if booking.payment_status != Booking.Payment.PENDING:
            return booking  # Already recorded by the other route.
        booking.razorpay_payment_id = payment_id
        booking.payment_status = Booking.Payment.PAID
        if (
            booking.status == Booking.Status.PENDING
            and session.status == Session.Status.PUBLISHED
            and not session.has_started
            and _seat_available(session, ignoring=booking)
        ):
            booking.status = Booking.Status.CONFIRMED
            booking.hold_expires_at = None
            booking.save()
        else:
            _mark_cancelled(booking)
    process_refund(booking)
    return booking


def cancel_booking(booking):
    with transaction.atomic():
        session, booking = _lock_booking(booking.pk)
        if booking.status == Booking.Status.CANCELLED:
            raise Conflict("This booking is already cancelled.")
        if session.has_started:
            raise Conflict("This session has already started, so it can't be cancelled.")
        _mark_cancelled(booking)
    process_refund(booking)
    return booking


def cancel_session(session):
    """Cancel a session together with every open booking, refunding paid ones."""
    with transaction.atomic():
        session = Session.objects.select_for_update().get(pk=session.pk)
        if session.status == Session.Status.CANCELLED or session.has_started:
            raise Conflict("Only upcoming sessions can be cancelled.")
        session.status = Session.Status.CANCELLED
        session.save(update_fields=["status", "updated_at"])
        bookings = list(
            session.bookings.select_for_update().exclude(status=Booking.Status.CANCELLED)
        )
        for booking in bookings:
            _mark_cancelled(booking)
    for booking in bookings:
        process_refund(booking)

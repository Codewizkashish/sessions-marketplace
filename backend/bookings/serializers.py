from rest_framework import serializers

from accounts.serializers import PublicUserSerializer
from catalog.models import Session

from .models import Booking


class BookedSessionSerializer(serializers.ModelSerializer):
    creator = PublicUserSerializer(read_only=True)

    class Meta:
        model = Session
        fields = [
            "id", "title", "category", "image_url", "starts_at", "ends_at",
            "duration_minutes", "location", "status", "creator",
        ]


class BookingSerializer(serializers.ModelSerializer):
    session = BookedSessionSerializer(read_only=True)
    meeting_url = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            "id", "session", "status", "payment_status", "amount", "hold_expires_at",
            "created_at", "meeting_url",
        ]

    def get_meeting_url(self, booking):
        confirmed = booking.status == Booking.Status.CONFIRMED
        return booking.session.meeting_url if confirmed else ""


class AttendeeBookingSerializer(serializers.ModelSerializer):
    """What a creator sees about bookings on their sessions."""

    session_title = serializers.CharField(source="session.title", read_only=True)
    attendee = PublicUserSerializer(source="user", read_only=True)
    attendee_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = Booking
        fields = [
            "id", "session", "session_title", "attendee", "attendee_email", "status",
            "payment_status", "amount", "created_at",
        ]


class BookRequestSerializer(serializers.Serializer):
    session = serializers.IntegerField(min_value=1, max_value=2**63 - 1)


class VerifyPaymentSerializer(serializers.Serializer):
    razorpay_payment_id = serializers.RegexField(r"^pay_[A-Za-z0-9]+$", max_length=64)
    razorpay_signature = serializers.CharField(max_length=256)

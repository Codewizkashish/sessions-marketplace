from django.utils import timezone
from rest_framework import serializers

from accounts.serializers import PublicUserSerializer
from core.images import clean_image

from .models import Session


class SessionSerializer(serializers.ModelSerializer):
    """Public card and detail data. Expects a queryset built with with_seats()."""

    creator = PublicUserSerializer(read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    seats_left = serializers.SerializerMethodField()

    class Meta:
        model = Session
        fields = [
            "id", "title", "description", "category", "category_label", "image_url", "price",
            "starts_at", "ends_at", "duration_minutes", "capacity", "seats_left", "location",
            "status", "creator",
        ]

    def get_seats_left(self, session):
        return max(session.capacity - session.seats_taken, 0)


class SessionDetailSerializer(SessionSerializer):
    my_booking = serializers.SerializerMethodField()
    meeting_url = serializers.SerializerMethodField()

    class Meta(SessionSerializer.Meta):
        fields = [*SessionSerializer.Meta.fields, "my_booking", "meeting_url"]

    def _booking(self, session):
        user = self.context["request"].user
        if not user.is_authenticated:
            return None
        return session.bookings.filter(user=user).active().first()

    def get_my_booking(self, session):
        booking = self._booking(session)
        return {"id": booking.id, "status": booking.status} if booking else None

    def get_meeting_url(self, session):
        booking = self._booking(session)
        is_owner = session.creator_id == self.context["request"].user.id
        if is_owner or (booking and booking.status == "confirmed"):
            return session.meeting_url
        return ""


class CreatorSessionSerializer(SessionSerializer):
    image = serializers.ImageField(write_only=True, required=False)
    status = serializers.ChoiceField(
        choices=[Session.Status.DRAFT, Session.Status.PUBLISHED], required=False
    )

    # Sessions with any booking, even a cancelled one, are kept as a record.
    can_delete = serializers.SerializerMethodField()

    class Meta(SessionSerializer.Meta):
        fields = [*SessionSerializer.Meta.fields, "image", "meeting_url", "can_delete"]
        read_only_fields = ["ends_at"]

    def get_can_delete(self, session):
        return not session.bookings.exists()

    def validate_image(self, upload):
        return clean_image(upload, (1600, 1600))

    def validate_price(self, value):
        if 0 < value < 1:
            raise serializers.ValidationError("Use 0 for a free session, or at least 1 rupee.")
        return value

    def validate_starts_at(self, value):
        unchanged = self.instance and self.instance.starts_at == value
        if not unchanged and value <= timezone.now():
            raise serializers.ValidationError("Choose a start time in the future.")
        return value

    def validate(self, attrs):
        if self.instance:
            taken = self.instance.seats_taken
            if attrs.get("capacity", self.instance.capacity) < taken:
                raise serializers.ValidationError(
                    {"capacity": f"{taken} seats are already booked, so capacity can't be lower."}
                )
            if attrs.get("status") == Session.Status.DRAFT and taken:
                raise serializers.ValidationError(
                    {"status": "People have booked this session. Cancel it instead of hiding it."}
                )
        return attrs

    def update(self, instance, validated_data):
        old = instance.image.name if "image" in validated_data else None
        instance = super().update(instance, validated_data)
        if old:
            instance.image.storage.delete(old)
        return instance

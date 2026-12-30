import json

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.utils import timezone
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet

from core.permissions import IsCreator

from . import razorpay, services
from .models import Booking
from .serializers import (
    AttendeeBookingSerializer,
    BookingSerializer,
    BookRequestSerializer,
    VerifyPaymentSerializer,
)


class BookingViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, GenericViewSet):
    """The signed-in person's own bookings."""

    lookup_value_regex = r"\d+"
    serializer_class = BookingSerializer
    throttle_scope = "booking"

    def get_queryset(self):
        bookings = self.request.user.bookings.select_related("session__creator")
        if self.action != "list":
            return bookings
        now = timezone.now()
        when = self.request.query_params.get("when")
        if when == "active":
            return bookings.active().filter(session__ends_at__gt=now).order_by("session__starts_at")
        if when == "past":
            ended = Q(session__ends_at__lte=now) | Q(status=Booking.Status.CANCELLED)
            return bookings.without_abandoned().filter(ended).order_by("-session__starts_at", "-id")
        return bookings.without_abandoned()

    def create(self, request):
        serializer = BookRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = services.book(request.user, serializer.validated_data["session"])
        data = {"booking": self.get_serializer(booking).data, "checkout": None}
        if booking.status == Booking.Status.PENDING:
            data["checkout"] = {
                "key": settings.RAZORPAY_KEY_ID,
                "order_id": booking.razorpay_order_id,
                "amount": booking.amount_paise,
                "currency": "INR",
            }
        return Response(data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return Response(self.get_serializer(services.cancel_booking(self.get_object())).data)

    @action(detail=True, methods=["post"], url_path="verify-payment")
    def verify_payment(self, request, pk=None):
        booking = self.get_object()
        serializer = VerifyPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment_id = serializer.validated_data["razorpay_payment_id"]
        signature = serializer.validated_data["razorpay_signature"]
        if not booking.razorpay_order_id or not razorpay.checkout_signature_is_valid(
            booking.razorpay_order_id, payment_id, signature
        ):
            raise ValidationError({"detail": "The payment could not be verified."})
        return Response(self.get_serializer(services.record_payment(booking, payment_id)).data)


class RazorpayWebhookView(APIView):
    """Confirms payments even if the customer closes the tab after paying."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "webhook"

    def post(self, request):
        if not settings.RAZORPAY_WEBHOOK_SECRET:
            raise Http404
        body = request.body
        if not razorpay.webhook_signature_is_valid(
            body, request.headers.get("X-Razorpay-Signature", "")
        ):
            raise ValidationError({"detail": "Invalid signature."})
        event = json.loads(body)
        if event.get("event") == "payment.captured":
            payment = event["payload"]["payment"]["entity"]
            order_id = payment.get("order_id")
            booking = Booking.objects.filter(razorpay_order_id=order_id).first() if order_id else None
            if booking:
                services.record_payment(booking, payment["id"])
        return Response({"status": "ok"})


class CreatorBookingListView(ListAPIView):
    permission_classes = [IsAuthenticated, IsCreator]
    serializer_class = AttendeeBookingSerializer

    def get_queryset(self):
        bookings = (
            Booking.objects.filter(session__creator=self.request.user)
            .without_abandoned()
            .select_related("session", "user")
        )
        session = self.request.query_params.get("session")
        if session:
            if not session.isdecimal():
                raise ValidationError({"session": "Must be a session id."})
            bookings = bookings.filter(session_id=session)
        return bookings


class CreatorStatsView(APIView):
    permission_classes = [IsAuthenticated, IsCreator]

    def get(self, request):
        upcoming = request.user.sessions.bookable().count()
        totals = Booking.objects.filter(session__creator=request.user).aggregate(
            confirmed=Count("id", filter=Q(status=Booking.Status.CONFIRMED)),
            attendees=Count("user", filter=Q(status=Booking.Status.CONFIRMED), distinct=True),
            revenue=Sum("amount", filter=Q(payment_status=Booking.Payment.PAID)),
        )
        return Response(
            {
                "upcoming_sessions": upcoming,
                "confirmed_bookings": totals["confirmed"],
                "attendees": totals["attendees"],
                "revenue": str(totals["revenue"] or 0),
            }
        )

from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from bookings.services import cancel_session
from core.exceptions import Conflict
from core.permissions import IsCreator
from core.throttling import UploadThrottleMixin

from .models import Session
from .serializers import CreatorSessionSerializer, SessionDetailSerializer, SessionSerializer


class PublicSessionViewSet(ReadOnlyModelViewSet):
    """Anyone can browse. Listing shows upcoming sessions only."""

    permission_classes = [AllowAny]
    lookup_value_regex = r"\d+"
    ORDERINGS = {"soonest": ["starts_at", "id"], "price": ["price", "id"], "newest": ["-id"]}

    def get_serializer_class(self):
        return SessionSerializer if self.action == "list" else SessionDetailSerializer

    def get_queryset(self):
        sessions = Session.objects.with_seats().select_related("creator")
        if self.action != "list":
            # Past and cancelled sessions stay reachable from a user's bookings.
            return sessions.exclude(status=Session.Status.DRAFT)
        params = self.request.query_params
        sessions = sessions.bookable()
        if category := params.get("category"):
            if category not in Session.Category.values:
                raise ValidationError({"category": "Unknown category."})
            sessions = sessions.filter(category=category)
        if search := params.get("search", "").replace("\x00", "").strip():
            sessions = sessions.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(creator__name__icontains=search)
            )
        if params.get("price") == "free":
            sessions = sessions.filter(price=0)
        elif params.get("price") == "paid":
            sessions = sessions.filter(price__gt=0)
        return sessions.order_by(*self.ORDERINGS.get(params.get("sort"), self.ORDERINGS["soonest"]))


class CreatorSessionViewSet(UploadThrottleMixin, ModelViewSet):
    """A creator's own sessions. Other creators' sessions return 404."""

    permission_classes = [IsAuthenticated, IsCreator]
    lookup_value_regex = r"\d+"
    serializer_class = CreatorSessionSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return (
            Session.objects.filter(creator=self.request.user)
            .with_seats()
            .select_related("creator")
            .order_by("-starts_at", "-id")
        )

    def _lock(self):
        # Blocks new bookings while capacity or existence is being checked.
        list(
            Session.objects.select_for_update()
            .filter(pk=self.kwargs["pk"], creator=self.request.user)
            .values_list("pk")
        )

    def perform_create(self, serializer):
        serializer.instance = serializer.save(creator=self.request.user)
        serializer.instance.seats_taken = 0

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        self._lock()
        session = self.get_object()
        if session.status == Session.Status.CANCELLED or session.has_started:
            raise Conflict("Cancelled and past sessions can't be edited.")
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def perform_destroy(self, instance):
        self._lock()
        if instance.bookings.exists():
            raise Conflict("This session has bookings on record, so it can only be cancelled.")
        image = instance.image
        instance.delete()
        if image:
            transaction.on_commit(lambda: image.storage.delete(image.name))

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        cancel_session(self.get_object())
        return Response(self.get_serializer(self.get_object()).data)
